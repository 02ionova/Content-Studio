from content_studio.agents.common import context, history
from content_studio.backend import Backend
from content_studio.schemas import Article, ArticleSection, ArticleTitle
from content_studio.state import PipelineState


def run(state: PipelineState, backend: Backend) -> dict:
    revision = state.draft is not None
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
            },
            ArticleTitle,
        ).title
        targets = [
            {
                "heading": s.heading,
                "target_words": state.target_word_count // len(state.draft.sections),
            }
            for s in state.draft.sections
        ]
    for index, section in enumerate(targets):
        previous = None
        if revision and index < len(state.draft.sections):
            previous = state.draft.sections[index].model_dump()
        payload = context(state) | {
            "outline": state.outline.model_dump(),
            "section": section,
            "existing_section": previous,
            "feedback": state.review_notes,
            "human_feedback": state.human_feedback,
            "already_written": [s.model_dump() for s in sections],
        }
        sections.append(backend.structured("writer", payload, ArticleSection))
    article = Article(title=title, sections=sections)
    return {
        "draft": article,
        "edited_article": None,
        "seo": None,
        "draft_history": history(state, article, "writer_revision" if revision else "writer"),
        "revision_count": state.revision_count + int(revision),
        "verification_status": "unverified",
        "approval_status": "pending",
        "final_markdown": "",
    }
