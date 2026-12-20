"""Synthetic fixtures are only injected into tests, never into the shipped application."""

import pytest

from content_studio.schemas import (
    Article,
    ArticleSection,
    ArticleTitle,
    ClaimReplacement,
    ClaimReview,
    FactReport,
    Outline,
    OutlineSection,
    ResearchCorpus,
    SectionPatch,
    SEOMetadata,
    Source,
)


@pytest.fixture(autouse=True)
def disable_external_tracing(monkeypatch, request):
    if request.node.get_closest_marker("live"):
        return
    monkeypatch.setenv("LANGSMITH_TRACING", "false")


class FakeBackend:
    def __init__(self, fail_reviews=0, editor_failure=False, api_error=False, seo_failure=False):
        self.fail_reviews = fail_reviews
        self.editor_failure = editor_failure
        self.seo_failure = seo_failure
        self.api_error = api_error
        self.review_calls = 0
        self.calls = []

    def research(self, topic, audience):
        if self.api_error:
            raise TimeoutError("Sensitive request data must not appear in UI")
        return ResearchCorpus(
            sources=[
                Source(
                    id="S1",
                    title="Synthetic test source",
                    url="https://example.com/a",
                    evidence="Test evidence: agents assist developers.",
                ),
                Source(
                    id="S2",
                    title="Synthetic second source",
                    url="https://example.org/b",
                    evidence="Test evidence: developers review agent outputs.",
                ),
            ],
            notes="Synthetic fixtures, not real research.",
        )

    def structured(self, role, payload, schema):
        self.calls.append((role, payload))
        if schema is Outline:
            return Outline(
                title="Understanding AI agents",
                sections=[
                    OutlineSection(
                        heading="Developer workflow",
                        subsections=[],
                        key_claims=["Agents assist developers"],
                        source_ids=["S1"],
                        target_words=300,
                    )
                ],
            )
        if schema is ArticleTitle:
            return ArticleTitle(title="Understanding AI agents")
        body = "AI agents assist developers [S1](https://example.com/a). " + " ".join(
            ["Consider the workflow carefully."] * 74
        )
        section = ArticleSection(heading="Developer workflow", markdown=body)
        if schema is ArticleSection:
            return section
        if schema is SectionPatch:
            return SectionPatch(
                replacements=[
                    ClaimReplacement(
                        claim_index=claim["claim_index"], replacement="AI agents assist developers"
                    )
                    for claim in payload["rejected_excerpts"]
                ]
            )
        if schema is Article:
            if self.editor_failure:
                section.markdown += " Editors invented a statistic."
            return Article(title="Understanding AI agents", sections=[section])
        if schema is SEOMetadata:
            return SEOMetadata(
                title="Understanding AI agents",
                meta_description="Explore AI agents and developer workflows with "
                "careful review and evidence-based guidance.",
                slug="understanding-ai-agents",
                primary_keyword="AI agents",
                secondary_keywords=["developer workflow"],
                tags=["AI"],
                recommendations=["Review search intent"],
            )
        if schema is FactReport:
            self.review_calls += 1
            bad = self.review_calls <= self.fail_reviews
            if payload["purpose"] == "Edited article" and self.editor_failure:
                bad = True
            if payload["purpose"] == "SEO metadata" and self.seo_failure:
                bad = True
            claim = (
                "Understanding AI agents"
                if payload["purpose"] == "SEO metadata"
                else ("AI agents assist developers")
            )
            return FactReport(
                coverage_complete=True,
                claims=[
                    ClaimReview(
                        claim=claim,
                        source_ids=["S1"],
                        classification="unsupported" if bad else "supported",
                        explanation="Synthetic test assessment",
                        correction="Remove unsupported content",
                    )
                ],
                review_notes=["Correct the synthetic claim"] if bad else [],
            )
        raise AssertionError(f"Unexpected schema: {schema}")


@pytest.fixture
def fake():
    return FakeBackend()
