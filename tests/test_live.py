"""Opt-in paid test; never substitutes synthetic evidence for remote service validation."""

import os

import pytest

from content_studio.config import Settings
from content_studio.runtime import Studio
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState


@pytest.mark.live
@pytest.mark.skipif(
    os.getenv("RUN_LIVE_TESTS") != "1", reason="Set RUN_LIVE_TESTS=1 for paid API test"
)
def test_real_openai_web_search_and_langsmith(tmp_path):
    settings = Settings(artifact_dir=tmp_path, checkpoint_path=tmp_path / "live.sqlite")
    assert not settings.problems(), "Configure OpenAI, LangSmith, and tracing in .env"
    studio = Studio(settings)
    try:
        initial = PipelineState(topic="How AI agents support code review", target_word_count=500)
        state, paused = studio.run(initial.run_id, initial=initial)
        assert paused, state.errors or state.review_notes
        assert state.research and len(state.research.sources) >= 2
        assert state.verification_status == "verified"
        assert state.trace_url, "Could not confirm a remotely uploaded LangSmith trace"
        # An automated test cannot provide human approval; reject the generated draft to finish.
        state, paused = studio.run(initial.run_id, decision=ApprovalDecision(action="reject"))
        assert state.execution_status == "rejected"
        assert not paused
        assert not list(tmp_path.rglob("article.md"))
    finally:
        studio.close()
