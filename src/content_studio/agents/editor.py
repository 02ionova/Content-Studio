from content_studio.agents.common import body_words, context, history, rejected_claims
from content_studio.backend import Backend
from content_studio.schemas import Article
from content_studio.state import PipelineState


def run(state: PipelineState, backend: Backend) -> dict:
    minimum, maximum = 0.7 * state.target_word_count, 1.3 * state.target_word_count
    original_words = sum(body_words(s.markdown) for s in state.draft.sections)
    # A local factual patch retains the earlier style edit. Rewriting it again
    # would risk reintroducing the very claim the writer just corrected.
    if state.edited_article == state.draft:
        article = state.draft
    else:
        article = backend.structured(
            "editor",
            context(state)
            | {
                "article": state.draft.model_dump(),
                "current_body_words": original_words,
                "minimum_body_words": minimum,
                "maximum_body_words": maximum,
                "previous_corrections": rejected_claims(state),
            },
            Article,
        )
    words = sum(body_words(s.markdown) for s in article.sections)
    versions = history(state, article, "editor")
    if not minimum <= words <= maximum and minimum <= original_words <= maximum:
        # Reject the edit, not an already length-compliant draft. The retained text
        # still passes through full final factual validation before SEO.
        versions[-1] = versions[-1].model_copy(update={"stage": "editor_rejected_length"})
        article, words = state.draft, original_words
        retained = history(
            state.model_copy(update={"draft_history": versions}), article, "editor_retained_draft"
        )
        versions = retained
    within_length = minimum <= words <= maximum
    return {
        "edited_article": article,
        "draft_history": versions,
        "review_notes": []
        if within_length
        else [f"Edited body has {words} words; target is {state.target_word_count} within 30%."],
        "verification_status": "unverified",
    }
