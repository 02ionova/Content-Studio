from content_studio.agents import writer
from content_studio.schemas import Article, ArticleSection, ClaimReview, FactReport, Outline
from content_studio.state import PipelineState


def test_factual_revision_preserves_unaffected_sections(fake):
    research = fake.research("AI development", "developers")
    outline = fake.structured("outliner", {}, Outline)
    unchanged = ArticleSection(heading="Keep this section", markdown="Unaffected original prose.")
    state = PipelineState(
        topic="AI development",
        target_word_count=300,
        research=research,
        outline=outline,
        draft=Article(
            title=outline.title,
            sections=[
                ArticleSection(heading="Fix this section", markdown="Unsupported claim."),
                unchanged,
            ],
        ),
        review_notes=["Remove the unsupported claim"],
        fact_reports=[
            FactReport(
                coverage_complete=True,
                claims=[
                    ClaimReview(
                        claim="Unsupported claim.",
                        source_ids=[],
                        classification="unsupported",
                        explanation="Missing evidence",
                        correction="Remove it",
                    )
                ],
                review_notes=[],
            ),
        ],
    )
    result = writer.run(state, fake)
    assert result["draft"].sections[1] == unchanged
    section_calls = [
        payload for role, payload in fake.calls if role == "writer" and "section" in payload
    ]
    assert len(section_calls) == 1
    assert section_calls[0]["existing_section"]["markdown"] == "Unsupported claim."
    assert result["revision_count"] == 1
