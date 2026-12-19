"""Real Responses API integration, isolated behind an injectable testing boundary."""

import json
from importlib.resources import files
from typing import Protocol, TypeVar

from langsmith import traceable
from langsmith.wrappers import wrap_openai
from openai import OpenAI
from pydantic import BaseModel

from content_studio.config import Settings
from content_studio.schemas import ResearchCorpus
from content_studio.tracing import configure_tracing

T = TypeVar("T", bound=BaseModel)


class Backend(Protocol):
    def structured(self, role: str, payload: dict, schema: type[T]) -> T: ...
    def research(self, topic: str, audience: str) -> ResearchCorpus: ...


def prompt(role: str) -> str:
    return files("content_studio").joinpath(f"prompts/{role}.txt").read_text(encoding="utf-8")


def grounded_corpus(
    corpus: ResearchCorpus,
    text: str,
    allowed: set[str],
    limit: int,
    passages: dict[str, list[str]] | None = None,
):
    """Reject hallucinated URLs and evidence not present in the search synthesis."""
    if len(corpus.sources) > limit:
        raise ValueError("Research exceeded the configured source limit")
    for source in corpus.sources:
        if str(source.url) not in allowed:
            raise ValueError("Research returned a URL absent from web-search citations")
        if passages is not None and not any(
            source.evidence in passage for passage in passages.get(str(source.url), [])
        ):
            raise ValueError("Evidence must come from a passage citing its corresponding source")
        if source.evidence not in text:
            raise ValueError("Evidence must be an exact excerpt of the cited research synthesis")
    return corpus.model_copy(update={"notes": text})


class OpenAIBackend:
    def __init__(self, settings: Settings):
        if problems := settings.problems():
            raise ValueError(" ".join(problems))
        self.settings = settings
        configure_tracing(settings)
        self.client = wrap_openai(
            OpenAI(
                api_key=settings.openai_api_key.get_secret_value(),
                timeout=settings.api_timeout,
                max_retries=settings.api_max_retries,
            )
        )

    @traceable(name="Structured agent response")
    def structured(self, role: str, payload: dict, schema: type[T]) -> T:
        response = self.client.responses.parse(
            model=self.settings.model_for(role),
            instructions=prompt(role),
            input=json.dumps(payload, ensure_ascii=False),
            text_format=schema,
            max_output_tokens=self.settings.max_output_tokens,
            store=False,
        )
        if response.status != "completed" or response.output_parsed is None:
            raise ValueError("Model refused or returned an incomplete structured response")
        return response.output_parsed

    @traceable(name="OpenAI web research", run_type="tool")
    def research(self, topic: str, audience: str) -> ResearchCorpus:
        response = self.client.responses.create(
            model=self.settings.openai_research_model,
            instructions=prompt("researcher"),
            input=json.dumps(
                {"topic": topic, "audience": audience, "maximum_sources": self.settings.max_sources}
            ),
            tools=[{"type": "web_search", "search_context_size": "medium"}],
            tool_choice="required",
            include=["web_search_call.action.sources"],
            max_tool_calls=self.settings.max_web_calls,
            max_output_tokens=self.settings.max_output_tokens,
            store=False,
        )
        if response.status != "completed":
            raise ValueError("Research response was incomplete")
        data = response.model_dump()
        catalog = {}
        passages = {}
        searched = False
        for item in data.get("output", []):
            if item.get("type") == "web_search_call":
                searched = True
            if item.get("type") != "message":
                continue
            for content in item.get("content", []):
                for annotation in content.get("annotations", []):
                    if annotation.get("type") == "url_citation":
                        url = annotation["url"]
                        catalog[url] = annotation.get("title", url)
                        text = content.get("text", "")
                        start = annotation.get("start_index", 0)
                        end = annotation.get("end_index", start)
                        # Keep the paragraph associated with this specific provider citation.
                        left = text.rfind("\n\n", 0, start)
                        right = text.find("\n\n", end)
                        passage = text[
                            left + 2 if left >= 0 else 0 : right if right >= 0 else len(text)
                        ]
                        passages.setdefault(url, []).append(passage)
        if not searched or len(catalog) < 2:
            raise ValueError("Insufficient web-search evidence: need at least two cited sources")
        # Extraction is a separate structured call: search/tool output remains untrusted data.
        corpus = self.structured(
            "researcher",
            {
                "task": "Extract a corpus from this web-search response. Use ONLY catalog "
                "URLs. Evidence must be exact excerpts of synthesis, not invented quotations. "
                "Use IDs S1, S2, etc. Set unknown publication dates to null.",
                "maximum_sources": self.settings.max_sources,
                "catalog": catalog,
                "cited_passages": passages,
                "synthesis": response.output_text,
            },
            ResearchCorpus,
        )
        # HttpUrl normalizes bare hosts with a trailing slash.
        from pydantic import HttpUrl

        allowed = {str(HttpUrl(url)) for url in catalog}
        grounded = grounded_corpus(
            corpus,
            response.output_text,
            allowed,
            self.settings.max_sources,
            {str(HttpUrl(url)): snippets for url, snippets in passages.items()},
        )

        titles = {str(HttpUrl(url)): title for url, title in catalog.items()}
        return grounded.model_copy(
            update={
                "sources": [
                    source.model_copy(update={"title": titles[str(source.url)]})
                    for source in grounded.sources
                ]
            }
        )
