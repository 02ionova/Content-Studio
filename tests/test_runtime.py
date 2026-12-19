from content_studio.config import Settings
from content_studio.runtime import Studio
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState


def test_streamed_events_and_durable_service(tmp_path, fake):
    settings = Settings(
        _env_file=None,
        artifact_dir=tmp_path / "output",
        checkpoint_path=tmp_path / "run.sqlite",
        langsmith_tracing=False,
    )
    service = Studio(settings, fake)
    state = PipelineState(topic="AI development", target_word_count=300)
    events = []
    result, paused = service.run(
        state.run_id, initial=state, callback=lambda state, event: events.append(event)
    )
    assert paused
    assert any(e and e["status"] == "Running" for e in events)
    assert result.verification_status == "verified"
    service.close()
    service = Studio(settings, fake)
    result, paused = service.run(state.run_id, decision=ApprovalDecision(action="approve"))
    assert not paused
    assert result.execution_status == "published"
    service.close()
