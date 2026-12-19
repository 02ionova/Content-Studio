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
