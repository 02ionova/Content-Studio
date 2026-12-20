from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from openai import RateLimitError

from content_studio.backend import OpenAIBackend
from content_studio.config import Settings
from content_studio.schemas import Outline


def test_backend_requires_credentials():
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        OpenAIBackend(Settings(_env_file=None, openai_api_key=None, langsmith_api_key=None))


def backend_without_network():
    backend = object.__new__(OpenAIBackend)
    backend.settings = Settings(_env_file=None)
    backend.client = Mock()
    return backend


def test_incomplete_or_refused_structured_response():
    backend = backend_without_network()
    backend.client.responses.parse.return_value = SimpleNamespace(
        status="incomplete", output_parsed=None
    )
    with pytest.raises(ValueError, match="incomplete"):
        backend.structured("outliner", {"topic": "test"}, Outline)


def test_api_errors_propagate_to_graph_error_boundary():
    backend = backend_without_network()
    response = httpx.Response(429, request=httpx.Request("POST", "https://api.openai.com"))
    backend.client.responses.parse.side_effect = RateLimitError(
        "Rate limited", response=response, body=None
    )
    with pytest.raises(RateLimitError):
        backend.structured("outliner", {}, Outline)


def test_search_requires_real_citations():
    backend = backend_without_network()
    backend.client.responses.create.return_value = SimpleNamespace(
        status="completed", output_text="No sources", model_dump=lambda: {"output": []}
    )
    with pytest.raises(ValueError, match="Insufficient"):
        backend.research("AI development", "developers")
    kwargs = backend.client.responses.create.call_args.kwargs
    assert kwargs["tools"][0]["type"] == "web_search"
    assert kwargs["tool_choice"] == "required"
    assert "web_search_call.action.sources" in kwargs["include"]


def test_real_shaped_web_response_extracts_only_cited_evidence():
    from content_studio.schemas import Source

    backend = backend_without_network()
    text = "Agents assist developers.\n\nDevelopers review agent outputs."
    sources = [
        Source(
            id="S1",
            title="Test source",
            url="https://example.com/a",
            evidence="Agents assist developers.",
        ),
        Source(
            id="S2",
            title="Second source",
            url="https://example.org/b",
            evidence="Developers review agent outputs.",
        ),
    ]
    annotations = [
        {
            "type": "url_citation",
            "url": str(source.url),
            "title": source.title,
            "start_index": text.index(source.evidence),
            "end_index": text.index(source.evidence) + len(source.evidence),
        }
        for source in sources
    ]
    backend.client.responses.create.return_value = SimpleNamespace(
        status="completed",
        output_text=text,
        model_dump=lambda: {
            "output": [
                {"type": "web_search_call"},
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": text,
                            "annotations": annotations,
                        }
                    ],
                },
            ]
        },
    )
    backend.structured = Mock(side_effect=AssertionError("Evidence must not be rewritten"))
    result = backend.research("AI development", "developers")
    assert result.notes == text
    assert len(result.sources) == 2
    assert result.sources == sources
    backend.structured.assert_not_called()
    backend.client.responses.parse.assert_not_called()


@pytest.mark.parametrize("phase", ["structured", "research"])
def test_incomplete_response_identifies_output_limit(phase):
    backend = backend_without_network()
    response = SimpleNamespace(
        status="incomplete",
        output_parsed=None,
        incomplete_details=SimpleNamespace(reason="max_output_tokens"),
    )
    backend.client.responses.parse.return_value = response
    backend.client.responses.create.return_value = response
    from content_studio.diagnostics import PipelineDiagnostic

    with pytest.raises(PipelineDiagnostic, match="MAX_OUTPUT_TOKENS"):
        if phase == "structured":
            backend.structured("outliner", {}, Outline)
        else:
            backend.research("AI development", "developers")


def test_factual_review_uses_reasoning_without_changing_other_roles():
    from content_studio.schemas import FactReport

    backend = backend_without_network()
    backend.client.responses.parse.return_value = SimpleNamespace(
        status="completed", output_parsed=Mock()
    )
    backend.structured("fact_checker", {}, FactReport)
    assert backend.client.responses.parse.call_args.kwargs["reasoning"] == {"effort": "low"}
    backend.structured("outliner", {}, Outline)
    assert "reasoning" not in backend.client.responses.parse.call_args.kwargs


def test_reasoning_option_is_not_forced_on_unknown_model_override():
    from content_studio.schemas import FactReport

    backend = backend_without_network()
    backend.settings = Settings(_env_file=None, openai_fact_checker_model="gpt-4.1")
    backend.client.responses.parse.return_value = SimpleNamespace(
        status="completed", output_parsed=Mock()
    )
    backend.structured("fact_checker", {}, FactReport)
    assert "reasoning" not in backend.client.responses.parse.call_args.kwargs
