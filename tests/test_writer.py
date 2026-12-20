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


def test_claim_patch_preserves_all_surrounding_prose():
    from content_studio.schemas import ClaimReplacement, SectionPatch

    section = ArticleSection(
        heading="Limits",
        markdown="Verified opening. Invented 50% savings. Verified closing.",
    )
    patch = SectionPatch(
        replacements=[
            ClaimReplacement(claim_index=0, replacement="No savings estimate is established.")
        ]
    )
    result = writer.patch_section(section, patch, ["Invented 50% savings."])
    assert result.heading == section.heading
    assert result.markdown == (
        "Verified opening. No savings estimate is established. Verified closing."
    )
    assert section.markdown == "Verified opening. Invented 50% savings. Verified closing."


def test_claim_patch_rejects_unknown_indexes():
    import pytest

    from content_studio.schemas import ClaimReplacement, SectionPatch

    section = ArticleSection(heading="Limits", markdown="Verified. Unsupported.")
    patch = SectionPatch(replacements=[ClaimReplacement(claim_index=9, replacement="Changed")])
    with pytest.raises(ValueError, match="unknown rejected claim index"):
        writer.patch_section(section, patch, ["Unsupported."])
    assert section.markdown == "Verified. Unsupported."


def test_claim_patch_handles_overlapping_excerpts_without_corrupting_prose():
    from content_studio.schemas import ClaimReplacement, SectionPatch

    section = ArticleSection(
        heading="Limits", markdown="Opening. Unsupported detail here. Closing."
    )
    patch = SectionPatch(
        replacements=[
            ClaimReplacement(claim_index=0, replacement="Removed detail."),
            ClaimReplacement(claim_index=1, replacement="Shorter"),
        ]
    )
    result = writer.patch_section(
        section, patch, ["Unsupported detail here.", "Unsupported detail"]
    )
    assert result.markdown == "Opening. Removed detail. Closing."
