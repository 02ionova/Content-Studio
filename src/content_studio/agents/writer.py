import re

from content_studio.agents.common import body_words, context, history, rejected_claims, word_budgets
from content_studio.backend import Backend
from content_studio.schemas import Article, ArticleSection, ArticleTitle, SectionPatch
from content_studio.state import PipelineState


def sections_to_revise(state: PipelineState) -> set[int]:
    """Retain unaffected sections; broad human/coverage/length/citation issues need a full pass."""
    all_sections = set(range(len(state.draft.sections)))
    if state.human_feedback or not state.fact_reports:
        return all_sections
    report = state.fact_reports[-1]
    if report.validation_errors or not report.coverage_complete:
        return all_sections
    failing = [claim for claim in report.factual_claims if claim.classification != "supported"]
    if not failing and state.review_notes:
        return all_sections
    return {
        index
        for index, section in enumerate(state.draft.sections)
        if any(
            claim.claim in section.markdown or claim.claim in section.heading for claim in failing
        )
    }


def can_patch_claims(state: PipelineState) -> bool:
    if state.human_feedback or not state.fact_reports:
        return False
    report = state.fact_reports[-1]
    return (
        report.coverage_complete
        and not report.validation_errors
        and any(claim.classification != "supported" for claim in report.factual_claims)
    )


def patch_section(
    section: ArticleSection, patch: SectionPatch, claims: list[str]
) -> ArticleSection:
    replacements = {}
    for edit in patch.replacements:
        if not 0 <= edit.claim_index < len(claims):
            raise ValueError("Revision patch referenced an unknown rejected claim index")
        original = claims[edit.claim_index]
        if original in replacements:
            raise ValueError("Revision patch must target unique rejected claim indexes")
        replacements[original] = edit.replacement
    # Longest first handles overlapping reviewer excerpts without corrupting offsets.
    pattern = re.compile(
        "|".join(re.escape(text) for text in sorted(replacements, key=len, reverse=True))
    )

    def replace(match):
        return replacements[match.group()]

    return section.model_copy(
        update={
            "heading": pattern.sub(replace, section.heading),
            "markdown": pattern.sub(replace, section.markdown),
        }
    )


def run(state: PipelineState, backend: Backend) -> dict:
    revision = state.draft is not None
    preserve_edit = revision and state.edited_article is not None and can_patch_claims(state)
    if revision and state.revision_count >= state.max_revisions:
        raise ValueError("Revision budget exhausted")
    sections = []
    targets = [section.model_dump() for section in state.outline.sections]
    title = state.outline.title
    if revision:
        title = backend.structured(
            "writer",
            context(state)
            | {
                "task": "Revise the title using feedback; retain it if correct.",
                "existing_title": state.draft.title,
                "feedback": state.review_notes,
                "human_feedback": state.human_feedback,
                "previous_corrections": rejected_claims(state),
            },
            ArticleTitle,
        ).title
        budgets = word_budgets(
            [len(s.markdown.split()) for s in state.draft.sections], state.target_word_count
        )
        targets = [
            {"heading": s.heading, "target_words": budget}
            for s, budget in zip(state.draft.sections, budgets, strict=True)
        ]
    affected = sections_to_revise(state) if revision else set(range(len(targets)))
    for index, section in enumerate(targets):
        if revision and index not in affected:
            sections.append(state.draft.sections[index])
            continue
        previous = None
        if revision and index < len(state.draft.sections):
            previous = state.draft.sections[index].model_dump()
        payload = context(state) | {
            "outline": state.outline.model_dump(),
            "section": section,
            "existing_section": previous,
            "feedback": state.review_notes,
            "human_feedback": state.human_feedback,
            "previous_corrections": rejected_claims(state),
            "already_written": [s.model_dump() for s in sections],
            "minimum_section_words": round(section["target_words"] * 0.85),
            "maximum_section_words": round(section["target_words"] * 1.15),
        }
        if revision and can_patch_claims(state):
            existing = state.draft.sections[index]
            rejected = sorted(
                {
                    claim.claim
                    for claim in state.fact_reports[-1].factual_claims
                    if claim.classification != "supported"
                    and (claim.claim in existing.markdown or claim.claim in existing.heading)
                }
            )
            patch = backend.structured(
                "writer",
                payload
                | {
                    "task": "Return a SectionPatch, not a rewritten section. Replace only the "
                    "rejected excerpts listed below. Remove unsupported details rather "
                    "than introduce a new factual assertion. All other prose is retained "
                    "by the application. Keep citations valid.",
                    "rejected_excerpts": [
                        {"claim_index": i, "text": claim} for i, claim in enumerate(rejected)
                    ],
                },
                SectionPatch,
            )
            sections.append(patch_section(existing, patch, rejected))
        else:
            written = backend.structured("writer", payload, ArticleSection)
            count = body_words(written.markdown)
            if count < 0.8 * section["target_words"]:
                # One bounded length repair per rewritten section. Do not retry
                # factual patches or rewrite unaffected sections just to pad them.
                written = backend.structured(
                    "writer",
                    payload
                    | {
                        "existing_section": written.model_dump(),
                        "current_section_words": count,
                        "task": "Expand this short section to its section.target_words budget. "
                        "Keep the existing supported facts and citations. Add useful explanation "
                        "or explicitly framed practical advice, not invented facts or repetition. "
                        "Count only body words, excluding citation URLs and headings. "
                        "Return the complete expanded ArticleSection.",
                    },
                    ArticleSection,
                )
            sections.append(written)
    article = Article(title=title, sections=sections)
    return {
        "draft": article,
        "edited_article": article if preserve_edit else None,
        "seo": None,
        "draft_history": history(state, article, "writer_revision" if revision else "writer"),
        "revision_count": state.revision_count + int(revision),
        "verification_status": "unverified",
        "approval_status": "pending",
        "human_feedback": "",
        "final_markdown": "",
    }
