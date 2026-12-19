"""Shared serialization and revision helpers."""

from content_studio.state import PipelineState, Revision


def context(state: PipelineState) -> dict:
    return {
        "topic": state.topic,
        "audience": state.target_audience,
        "tone": state.tone,
        "target_word_count": state.target_word_count,
        "research": state.research.model_dump(mode="json") if state.research else None,
    }


def history(state: PipelineState, article, stage: str):
    return [
        *state.draft_history,
        Revision(
            version=len(state.draft_history) + 1,
            stage=stage,
            article=article,
            feedback=[*state.review_notes, state.human_feedback]
            if state.human_feedback
            else state.review_notes,
        ),
    ]
