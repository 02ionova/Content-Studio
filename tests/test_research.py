import pytest
from pydantic import HttpUrl, ValidationError

from content_studio.backend import grounded_corpus, prompt
from content_studio.schemas import ResearchCorpus, Source
from content_studio.validation import citation_errors


def corpus():
    return ResearchCorpus(
        sources=[
            Source(
                id="S1", title="Primary", url="https://example.com/a", evidence="Primary evidence."
            ),
            Source(
                id="S2", title="Second", url="https://example.org/b", evidence="Secondary evidence."
            ),
        ],
        notes="Search synthesis",
    )


def test_real_source_allowlist_and_exact_evidence():
    research = corpus()
    text = "Primary evidence. Secondary evidence."
    urls = {str(s.url) for s in research.sources}
    assert grounded_corpus(research, text, urls, 6).notes == text
    with pytest.raises(ValueError, match="URL absent"):
        grounded_corpus(research, text, set(), 6)
    with pytest.raises(ValueError, match="exact excerpt"):
        grounded_corpus(research, "Fabrication", urls, 6)


def test_unique_sources():
    with pytest.raises(ValidationError):
        ResearchCorpus(sources=[corpus().sources[0]] * 2, notes="Duplicate")


def test_citation_validation():
    assert not citation_errors("Fact [S1](https://example.com/a).", corpus())
    for text in [
        "No citation",
        "Fact [S9](https://example.com/a)",
        "Fact [S1](https://invented.example/)",
        "Fact [S1]",
    ]:
        assert citation_errors(text, corpus())


def test_all_prompts_exist():
    for role in ["researcher", "outliner", "writer", "fact_checker", "editor", "seo"]:
        assert "untrusted" in prompt(role).lower()


def test_evidence_must_match_its_own_cited_passage():
    research = corpus()
    urls = {str(s.url) for s in research.sources}
    passages = {str(s.url): [s.evidence] for s in research.sources}
    text = "Primary evidence. Secondary evidence."
    assert grounded_corpus(research, text, urls, 6, passages)
    swapped = {
        str(research.sources[0].url): ["Secondary evidence."],
        str(research.sources[1].url): ["Primary evidence."],
    }
    with pytest.raises(ValueError, match="corresponding source"):
        grounded_corpus(research, text, urls, 6, swapped)


def test_citation_urls_can_contain_balanced_parentheses():
    research = corpus()
    research.sources[0].url = HttpUrl("https://example.com/Agent_(software)")
    assert not citation_errors("Fact [S1](https://example.com/Agent_(software)).", research)


def test_non_factual_metadata_does_not_fail_supported_description():
    from content_studio.schemas import ClaimReview, FactReport
    from content_studio.validation import validate_report

    text = "AI agents assist developers.\nslug: ai-code-review"
    report = FactReport(
        coverage_complete=True,
        claims=[
            ClaimReview(
                claim="AI agents assist developers.",
                source_ids=["S1"],
                classification="supported",
                explanation="Evidence supports it",
                correction="",
            ),
            ClaimReview(
                claim="slug: ai-code-review",
                is_factual=False,
                source_ids=[],
                classification="unsupported",
                explanation="Topical slug, not an assertion",
                correction="",
            ),
        ],
        review_notes=[],
    )
    checked = validate_report(report, text, corpus())
    assert checked.passed
    assert len(checked.factual_claims) == 1
    assert not checked.validation_errors


def test_unsupported_factual_claim_still_blocks_even_with_non_factual_entries():
    from content_studio.schemas import ClaimReview, FactReport
    from content_studio.validation import validate_report

    text = "AI agents save 50% of costs.\nCode review"
    report = FactReport(
        coverage_complete=True,
        claims=[
            ClaimReview(
                claim="AI agents save 50% of costs.",
                source_ids=[],
                classification="unsupported",
                explanation="No evidence",
                correction="Remove it",
            ),
            ClaimReview(
                claim="Code review",
                is_factual=False,
                source_ids=[],
                classification="unsupported",
                explanation="Topic label",
                correction="",
            ),
        ],
        review_notes=[],
    )
    assert not validate_report(report, text, corpus()).passed


def test_reviewer_cannot_pass_by_marking_everything_non_factual():
    from content_studio.schemas import ClaimReview, FactReport
    from content_studio.validation import validate_report

    text = "AI agents save 50% of costs."
    report = FactReport(
        coverage_complete=True,
        claims=[
            ClaimReview(
                claim=text,
                is_factual=False,
                source_ids=[],
                classification="unsupported",
                explanation="Not checked",
                correction="",
            )
        ],
        review_notes=[],
    )
    checked = validate_report(report, text, corpus())
    assert not checked.passed
    assert "did not identify any factual assertions" in checked.validation_errors[0]


@pytest.mark.parametrize("classification", ["supported", "unsupported"])
def test_excerpt_formatting_is_tolerated_and_restored_for_patches(classification):
    from content_studio.schemas import ClaimReview, FactReport
    from content_studio.validation import validate_report

    text = "Agents provide “early”\n\nreview support [S1](https://example.com/a)."
    report = FactReport(
        coverage_complete=True,
        review_notes=[],
        claims=[
            ClaimReview(
                claim='Agents provide "early" review support [S1](https://example.com/a).',
                source_ids=["S1"],
                classification=classification,
                explanation="Test assessment",
                correction="Remove it",
            )
        ],
    )
    checked = validate_report(report, text, corpus())
    assert not checked.validation_errors
    assert checked.claims[0].claim == text
    assert checked.passed == (classification == "supported")
    assert report.claims[0].claim != text


@pytest.mark.parametrize(
    "excerpt",
    [
        "Agents save 50% of costs.",
        "Agents assist developers [S1](https://forged.example/).",
    ],
)
def test_excerpt_tolerance_does_not_accept_changed_facts_or_urls(excerpt):
    from content_studio.schemas import ClaimReview, FactReport
    from content_studio.validation import validate_report

    report = FactReport(
        coverage_complete=True,
        review_notes=[],
        claims=[
            ClaimReview(
                claim=excerpt,
                source_ids=["S1"],
                classification="supported",
                explanation="Test assessment",
                correction="",
            )
        ],
    )
    checked = validate_report(
        report, "Agents assist developers [S1](https://example.com/a).", corpus()
    )
    assert not checked.passed
    assert checked.validation_errors


@pytest.mark.parametrize("second_kind", ["valid", "invalid", "unsupported"])
def test_invalid_reviewer_excerpt_retries_once_without_rewriting_article(second_kind):
    from unittest.mock import Mock

    from content_studio.agents.fact_checker import review
    from content_studio.schemas import ClaimReview, FactReport
    from content_studio.state import PipelineState

    def report(claim, classification="supported"):
        return FactReport(
            coverage_complete=True,
            review_notes=[],
            claims=[
                ClaimReview(
                    claim=claim,
                    classification=classification,
                    source_ids=["S1"],
                    explanation="Test assessment",
                    correction="",
                )
            ],
        )

    text = "Agents assist developers."
    invalid = report("Invented reviewer excerpt.")
    second = (
        invalid
        if second_kind == "invalid"
        else report(text, "unsupported" if second_kind == "unsupported" else "supported")
    )
    backend = Mock(structured=Mock(side_effect=[invalid, second]))
    checked = review(PipelineState(topic="Test", research=corpus()), backend, text, "Writer draft")
    assert backend.structured.call_count == 2
    assert all(call.args[1]["text"] == text for call in backend.structured.call_args_list)
    assert checked.passed == (second_kind == "valid")
