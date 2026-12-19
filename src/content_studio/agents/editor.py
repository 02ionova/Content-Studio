import re

from content_studio.agents.common import context, history
from content_studio.backend import Backend
from content_studio.schemas import Article
from content_studio.state import PipelineState
from content_studio.validation import CITATION


def run(state: PipelineState, backend: Backend) -> dict:
    article = backend.structured(
        "editor",
        context(state)
        | {
            "article": state.draft.model_dump(),
        },
        Article,
    )
    body = " ".join(s.markdown for s in article.sections)
    words = len(re.findall(r"\b[\w'-]+\b", CITATION.sub("", body)))
    within_length = 0.8 * state.target_word_count <= words <= 1.2 * state.target_word_count
    return {
        "edited_article": article,
        "draft_history": history(state, article, "editor"),
        "review_notes": []
        if within_length
        else [f"Edited body has {words} words; target is {state.target_word_count} within 20%."],
        "verification_status": "unverified",
    }
