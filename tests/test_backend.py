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
