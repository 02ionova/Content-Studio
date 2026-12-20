import pytest
from pydantic import ValidationError

from content_studio.config import Settings
from content_studio.schemas import ApprovalDecision, SEOMetadata, Source
from content_studio.state import PipelineState


def test_state_defaults_and_bounds():
    state = PipelineState(topic="AI development")
    assert state.approval_status == "pending"
    assert state.verification_status == "unverified"
    assert state.revision_count == 0
    for kwargs in [{"topic": ""}, {"topic": "   "}, {"target_word_count": 5}, {"max_revisions": 9}]:
        with pytest.raises(ValidationError):
            PipelineState(**({"topic": "AI development"} | kwargs))


def test_source_rejects_bad_urls():
    for url in ["not a url", "http://localhost/private", "https://user:pass@example.com"]:
        with pytest.raises(ValidationError):
            Source(id="S1", title="Test", url=url, evidence="Evidence text.")


def test_feedback_required():
    with pytest.raises(ValidationError):
        ApprovalDecision(action="changes")


def test_seo_validation():
    with pytest.raises(ValidationError):
        SEOMetadata(
            title="Good title",
            meta_description="A useful description " * 2,
            slug="Unsafe Slug",
            primary_keyword="AI",
            secondary_keywords=["agents"],
            tags=["AI"],
            recommendations=[],
        )


def test_missing_credentials(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    settings = Settings(
        _env_file=None, openai_api_key=None, langsmith_api_key=None, langsmith_tracing=True
    )
    assert len(settings.problems()) == 2


def test_sdk_structured_schemas_use_supported_formats():
    # Exercise the installed SDK's actual strict-schema conversion without an HTTP request.
    from openai.lib._pydantic import to_strict_json_schema

    from content_studio.schemas import (
        Article,
        ArticleSection,
        ArticleTitle,
        FactReport,
        Outline,
        ResearchCorpus,
        SectionPatch,
    )

    supported_formats = {
        "date-time",
        "time",
        "date",
        "duration",
        "email",
        "hostname",
        "ipv4",
        "ipv6",
        "uuid",
    }

    def inspect(node):
        if isinstance(node, dict):
            if "format" in node:
                assert node["format"] in supported_formats
            if node.get("type") == "object":
                assert node.get("additionalProperties") is False
                assert set(node["required"]) == set(node["properties"])
            for value in node.values():
                inspect(value)
        elif isinstance(node, list):
            for item in node:
                inspect(item)

    for schema in [
        Article,
        ArticleSection,
        ArticleTitle,
        FactReport,
        Outline,
        ResearchCorpus,
        SectionPatch,
        SEOMetadata,
        SectionPatch,
    ]:
        inspect(to_strict_json_schema(schema))
