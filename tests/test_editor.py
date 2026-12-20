from unittest.mock import Mock

import pytest

from content_studio.agents import editor
from content_studio.schemas import Article, ArticleSection
from content_studio.state import PipelineState


@pytest.mark.parametrize(
    "words,accepted",
    [
        (699, False),
        (700, True),
        (726, True),
        (1300, True),
        (1301, False),
    ],
)
def test_body_length_allows_thirty_percent_but_still_bounds_extremes(words, accepted):
    article = Article(
        title="Test",
        sections=[
            ArticleSection(
                heading="Heading excluded from body count",
                markdown=" ".join(["word"] * words) + " [S1](https://example.com/a)",
            )
        ],
    )
    result = editor.run(
        PipelineState(topic="Test", target_word_count=1000, draft=article),
        Mock(structured=Mock(return_value=article)),
    )
    assert (not result["review_notes"]) == accepted


def test_editor_retains_compliant_draft_if_edit_is_too_short():
    original = Article(
        title="Test",
        sections=[
            ArticleSection(
                heading="Context",
                markdown=" ".join(["word"] * 950),
            )
        ],
    )
    shortened = Article(
        title="Test",
        sections=[
            ArticleSection(
                heading="Context",
                markdown="Short summary.",
            )
        ],
    )
    backend = Mock(structured=Mock(return_value=shortened))
    result = editor.run(
        PipelineState(topic="Test", target_word_count=1000, draft=original), backend
    )
    assert result["edited_article"] == original
    assert not result["review_notes"]
    assert result["verification_status"] == "unverified"
    assert [v.stage for v in result["draft_history"]] == [
        "editor_rejected_length",
        "editor_retained_draft",
    ]
    assert result["draft_history"][0].article == shortened
