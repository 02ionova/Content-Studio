import httpx
import pytest
from openai import AuthenticationError, BadRequestError, RateLimitError
from pydantic import ValidationError

from content_studio.diagnostics import PipelineDiagnostic, describe_failure
from content_studio.state import PipelineState


@pytest.mark.parametrize(
    ("error_type", "status", "code", "expected"),
    [
        (AuthenticationError, 401, "invalid_api_key", "authentication failed"),
        (RateLimitError, 429, "insufficient_quota", "quota is exhausted"),
        (RateLimitError, 429, "rate_limit_exceeded", "rate limit reached"),
        (BadRequestError, 400, "invalid_request", "Check model/tool access"),
    ],
)
def test_provider_details_are_actionable_without_exposing_payloads(
    error_type, status, code, expected
):
    response = httpx.Response(
        status,
        request=httpx.Request("POST", "https://api.openai.com"),
        headers={"x-secret": "private-header"},
    )
    error = error_type(
        "private-message sk-secret",
        response=response,
        body={"code": code, "input": "private-input"},
    )
    message = describe_failure("researcher", error)
    assert expected in message
    for secret in ["private-message", "sk-secret", "private-header", "private-input"]:
        assert secret not in message


def test_arbitrary_value_error_does_not_expose_its_message():
    assert "private-input" not in describe_failure("researcher", ValueError("private-input"))


def test_schema_errors_do_not_expose_input():
    with pytest.raises(ValidationError) as caught:
        PipelineState(topic="private-input", target_word_count="private-invalid-value")
    message = describe_failure("researcher", caught.value)
    assert "schema validation" in message
    assert "private-input" not in message
    assert "private-invalid-value" not in message


def test_diagnostic_catalog_rejects_arbitrary_messages():
    with pytest.raises(KeyError):
        PipelineDiagnostic("private-input")


def test_source_schema_diagnostic_identifies_field_and_rule():
    from content_studio.schemas import ResearchCorpus

    with pytest.raises(ValidationError) as caught:
        ResearchCorpus.model_validate(
            {
                "sources": [{"id": "S1", "title": "Test", "url": "private-url", "evidence": "x"}],
                "notes": "private-notes",
            }
        )
    message = describe_failure("researcher", caught.value)
    assert "sources.0.url: invalid URL" in message
    assert "sources.0.evidence: text is shorter than the minimum length" in message
    assert "private-url" not in message
    assert "private-notes" not in message


def test_duplicate_sources_have_specific_safe_diagnostic():
    from content_studio.schemas import ResearchCorpus

    source = {
        "id": "S1",
        "title": "Test",
        "url": "https://example.com",
        "evidence": "Evidence text",
    }
    with pytest.raises(ValidationError) as caught:
        ResearchCorpus.model_validate({"sources": [source, source], "notes": "Test"})
    assert "source IDs are duplicated" in describe_failure("researcher", caught.value)


def test_unknown_validation_locations_and_messages_are_not_disclosed():
    from pydantic import BaseModel, model_validator

    class UntrustedResult(BaseModel):
        @model_validator(mode="after")
        def invalid(self):
            raise ValueError("private-provider-message")

    with pytest.raises(ValidationError) as caught:
        UntrustedResult()
    message = describe_failure("researcher", caught.value)
    assert "invalid field value" in message
    assert "private-provider-message" not in message
