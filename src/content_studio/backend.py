"""Real Responses API integration, isolated behind an injectable testing boundary."""

import json
from importlib.resources import files
from typing import Protocol, TypeVar

from langsmith import traceable
from langsmith.wrappers import wrap_openai
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from content_studio.config import Settings
from content_studio.diagnostics import PipelineDiagnostic
from content_studio.schemas import ResearchCorpus, Source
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
        raise PipelineDiagnostic("source_limit")
    for source in corpus.sources:
        if str(source.url) not in allowed:
            raise PipelineDiagnostic("uncited_url")
        if passages is not None and not any(
            source.evidence in passage for passage in passages.get(str(source.url), [])
        ):
            raise PipelineDiagnostic("misaligned_evidence")
        if source.evidence not in text:
            raise PipelineDiagnostic("inexact_evidence")
    return corpus.model_copy(update={"notes": text})


def response_failure_code(response, fallback: str) -> str:
    details = getattr(response, "incomplete_details", None)
    if getattr(details, "reason", None) == "max_output_tokens":
        return "output_limit"
    return fallback


def corpus_from_search(data: dict, synthesis: str, limit: int) -> ResearchCorpus:
    """Copy evidence from provider-cited paragraphs, without asking a model to rewrite it.

    Search synthesis is untrusted evidence, not an original-page quotation. URLs must
    come from citation annotations; the broader list of searched URLs is not evidence.
    Invalid annotations are skipped rather than assigned to an unrelated passage.
    """
    sources = {}
    passages = {}
    searched = False
    for item in data.get("output", []):
        if item.get("type") == "web_search_call":
            searched = True
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") != "output_text":
                continue
            text = content.get("text", "")
            for annotation in content.get("annotations", []):
                if annotation.get("type") != "url_citation":
                    continue
                start = annotation.get("start_index")
                end = annotation.get("end_index")
                if (
                    type(start) is not int
                    or type(end) is not int
                    or not 0 <= start < end <= len(text)
                ):
                    continue
                left = text.rfind("\n\n", 0, start)
                right = text.find("\n\n", end)
                passage = text[left + 2 if left >= 0 else 0 : right if right >= 0 else len(text)]
                if passage not in synthesis:
                    continue
                try:
                    source = Source(
                        id=f"S{len(sources) + 1}",
                        title=annotation.get("title") or annotation.get("url"),
                        url=annotation.get("url"),
                        evidence=passage,
                        published_at=None,
                    )
                except ValidationError:
                    # Reject malformed/private URLs and unusably short evidence.
                    continue
                url = str(source.url)
                passages.setdefault(url, []).append(passage)
                if url not in sources and len(sources) < limit:
                    sources[url] = source
    if not searched or len(sources) < 2:
        raise PipelineDiagnostic("missing_citations")
    corpus = ResearchCorpus(sources=list(sources.values()), notes=synthesis)
    return grounded_corpus(corpus, synthesis, set(passages), limit, passages)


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
        model = self.settings.model_for(role)
        options = {}
        if role == "fact_checker" and model in {"gpt-5.4-mini", "gpt-5.4-mini-2026-03-17"}:
            # Semantic evidence comparison needs reasoning, unlike short formatting tasks.
            options["reasoning"] = {"effort": "low"}
        response = self.client.responses.parse(
            model=model,
            instructions=prompt(role),
            input=json.dumps(payload, ensure_ascii=False),
            text_format=schema,
            **options,
            max_output_tokens=self.settings.max_output_tokens,
            store=False,
        )
        if response.status != "completed" or response.output_parsed is None:
            raise PipelineDiagnostic(response_failure_code(response, "structured_response"))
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
            raise PipelineDiagnostic(response_failure_code(response, "research_incomplete"))
        return corpus_from_search(
            response.model_dump(), response.output_text, self.settings.max_sources
        )
