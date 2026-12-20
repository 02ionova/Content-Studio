from content_studio.agents import fact_checker, outliner, seo, writer
from content_studio.agents.common import context, word_budgets
from content_studio.schemas import (
    Article,
    ArticleSection,
    ClaimReview,
    FactReport,
    Outline,
    OutlineSection,
)
from content_studio.state import PipelineState


def test_uncited_notes_never_enter_writing_or_review_context(fake):
    research = fake.research("AI development", "developers")
    research.notes = "UNSUPPORTED extra use cases must not enter the model's evidence context."
    state = PipelineState(
        topic="AI development",
        research=research,
        draft=Article(
            title="AI agents",
            sections=[ArticleSection(heading="Workflow", markdown="AI agents assist developers")],
        ),
    )
    assert "notes" not in context(state)["research"]
    fact_checker.run(state, fake)
    payload = fake.calls[-1][1]
    assert "notes" not in payload["research"]
    assert payload["research"]["sources"][0]["evidence"] == research.sources[0].evidence


def test_outline_budgets_sum_to_requested_article_length(fake, monkeypatch):
    original = fake.structured

    def structured(role, payload, schema):
        if schema is Outline:
            return Outline(
                title="AI agents",
                sections=[
                    OutlineSection(
                        heading=f"Section {i}",
                        subsections=[],
                        key_claims=[],
                        source_ids=["S1"],
                        target_words=budget,
                    )
                    for i, budget in enumerate([90, 160, 110, 200])
                ],
            )
        return original(role, payload, schema)

    monkeypatch.setattr(fake, "structured", structured)
    state = PipelineState(
        topic="AI development", target_word_count=500, research=fake.research("AI", "developers")
    )
    result = outliner.run(state, fake)["outline"]
    assert sum(section.target_words for section in result.sections) == 500
    assert all(section.target_words >= 30 for section in result.sections)
    assert result.sections[-1].target_words > result.sections[0].target_words


def test_writer_keeps_earlier_rejected_claims_available(fake):
    research = fake.research("AI", "developers")
    outline = fake.structured("outliner", {}, Outline)
    earlier = ClaimReview(
        claim="Invented savings statistic",
        source_ids=[],
        classification="unsupported",
        explanation="Not in evidence",
        correction="Remove the savings claim",
    )
    latest = ClaimReview(
        claim="Another unsupported claim",
        source_ids=[],
        classification="unsupported",
        explanation="Not in evidence",
        correction="Remove this too",
    )
    state = PipelineState(
        topic="AI development",
        research=research,
        outline=outline,
        draft=Article(
            title="AI",
            sections=[ArticleSection(heading="Workflow", markdown="Another unsupported claim")],
        ),
        review_notes=["Remove this too"],
        fact_reports=[
            FactReport(coverage_complete=True, claims=[claim], review_notes=[])
            for claim in [earlier, latest]
        ],
    )
    writer.run(state, fake)
    payloads = [payload for role, payload in fake.calls if role == "writer"]
    assert payloads
    for payload in payloads:
        assert {item["claim"] for item in payload["previous_corrections"]} == {
            earlier.claim,
            latest.claim,
        }


def test_seo_audit_uses_readable_values_without_json_escaping(fake):
    research = fake.research("AI", "developers")
    article = Article(title="AI", sections=[ArticleSection(heading="Workflow", markdown="Text")])
    state = PipelineState(topic="AI development", research=research, edited_article=article)
    seo.run(state, fake)
    audit = fake.calls[-1][1]
    assert audit["text"].startswith("title: Understanding AI agents\n")
    assert "notes" not in audit["research"]


def test_word_budget_distribution_does_not_inflate_short_articles():
    for target, weights in [(300, [200] * 4), (500, [90, 160, 110, 200]), (1000, [100] * 6)]:
        budgets = word_budgets(weights, target)
        assert sum(budgets) == target
        assert min(budgets) >= 30


def test_short_section_gets_one_bounded_expansion_with_measured_count(fake, monkeypatch):
    original = fake.structured
    writing = []

    def structured(role, payload, schema):
        if schema is ArticleSection:
            writing.append(payload)
            return ArticleSection(heading="Workflow", markdown="Only three words")
        return original(role, payload, schema)

    monkeypatch.setattr(fake, "structured", structured)
    state = PipelineState(
        topic="Test",
        target_word_count=300,
        research=fake.research("AI", "developers"),
        outline=fake.structured("outliner", {}, Outline),
    )
    result = writer.run(state, fake)
    assert len(writing) == 2  # A persistently short response cannot create an unbounded loop.
    assert writing[1]["current_section_words"] == 3
    assert writing[1]["minimum_section_words"] == 255
    assert writing[1]["existing_section"]["markdown"] == "Only three words"
    assert result["revision_count"] == 0
