"""Regression tests for copying provider citations without model re-extraction."""

import pytest

from content_studio.backend import corpus_from_search
from content_studio.diagnostics import PipelineDiagnostic


def search_data(entries):
    contents = []
    for index, (url, passage) in enumerate(entries):
        marker = f"[citation {index}]"
        text = f"{passage} {marker}"
        contents.append(
            {
                "type": "output_text",
                "text": text,
                "annotations": [
                    {
                        "type": "url_citation",
                        "url": url,
                        "title": f"Provider title {index}",
                        "start_index": len(passage) + 1,
                        "end_index": len(text),
                    }
                ],
            }
        )
    return (
        {"output": [{"type": "web_search_call"}, {"type": "message", "content": contents}]},
        "\n".join(content["text"] for content in contents),
    )


def test_verbatim_unicode_evidence_stays_with_its_source():
    data, text = search_data(
        [
            ("https://example.com/a", "Marketing teams use AI for research — with human review."),
            ("https://example.org/b", "Costs and quality depend on the workflow, not a guarantee."),
        ]
    )
    result = corpus_from_search(data, text, 6)
    for source, content in zip(result.sources, data["output"][1]["content"], strict=True):
        assert source.evidence == content["text"]
        assert str(source.url) == content["annotations"][0]["url"]
        assert source.title == content["annotations"][0]["title"]
        assert source.published_at is None
    assert result.notes == text


def test_duplicate_normalized_urls_and_source_budget():
    data, text = search_data(
        [
            ("https://example.com", "The first cited paragraph provides useful evidence."),
            ("https://example.com/", "Another citation to the same source must not duplicate it."),
            ("https://example.org/b", "The second distinct source provides more evidence."),
            ("https://example.net/c", "The third source exceeds this run's source budget."),
        ]
    )
    result = corpus_from_search(data, text, 2)
    assert [s.id for s in result.sources] == ["S1", "S2"]
    assert [str(s.url) for s in result.sources] == ["https://example.com/", "https://example.org/b"]
    assert result.sources[0].evidence == data["output"][1]["content"][0]["text"]


@pytest.mark.parametrize(
    "url", ["not-a-url", "ftp://example.com", "http://localhost", "https://user:pass@example.com"]
)
def test_invalid_source_is_skipped_without_losing_valid_sources(url):
    data, text = search_data(
        [
            (url, "Invalid source must not enter the corpus."),
            ("https://example.com/a", "First valid source has enough evidence."),
            ("https://example.org/b", "Second valid source has enough evidence."),
        ]
    )
    result = corpus_from_search(data, text, 6)
    assert [s.id for s in result.sources] == ["S1", "S2"]
    assert len(result.sources) == 2


@pytest.mark.parametrize("start,end", [(None, 5), (-1, 5), (0, 9999), ("0", 5), (True, 5), (5, 5)])
def test_bad_offsets_cannot_attach_evidence_to_the_wrong_source(start, end):
    data, text = search_data(
        [
            ("https://example.net/bad", "This paragraph must not be used without valid offsets."),
            ("https://example.com/a", "First valid source has enough evidence."),
            ("https://example.org/b", "Second valid source has enough evidence."),
        ]
    )
    annotation = data["output"][1]["content"][0]["annotations"][0]
    annotation.update(start_index=start, end_index=end)
    result = corpus_from_search(data, text, 6)
    assert "https://example.net/bad" not in {str(s.url) for s in result.sources}


def test_uncited_search_results_do_not_count_as_evidence():
    data = {
        "output": [
            {
                "type": "web_search_call",
                "action": {
                    "sources": [{"url": "https://example.com"}, {"url": "https://example.org"}]
                },
            }
        ]
    }
    with pytest.raises(PipelineDiagnostic, match="at least two cited sources"):
        corpus_from_search(data, "An uncited synthesis is not evidence.", 6)


def test_annotations_without_actual_search_are_rejected():
    data, text = search_data(
        [
            ("https://example.com/a", "First source has enough evidence."),
            ("https://example.org/b", "Second source has enough evidence."),
        ]
    )
    data["output"].pop(0)
    with pytest.raises(PipelineDiagnostic, match="at least two cited sources"):
        corpus_from_search(data, text, 6)


def test_paragraph_boundaries_keep_uncited_claims_out_of_evidence():
    data, text = search_data(
        [
            ("https://example.com/a", "First source has enough evidence."),
            ("https://example.org/b", "Second source has enough evidence."),
        ]
    )
    content = data["output"][1]["content"][0]
    prefix = "Uncited claim must not become evidence.\n\n"
    content["text"] = prefix + content["text"] + "\n\nAnother uncited claim."
    annotation = content["annotations"][0]
    annotation["start_index"] += len(prefix)
    annotation["end_index"] += len(prefix)
    text = "\n".join(c["text"] for c in data["output"][1]["content"])
    result = corpus_from_search(data, text, 6)
    assert "Uncited claim" not in result.sources[0].evidence
    assert "Another uncited" not in result.sources[0].evidence
