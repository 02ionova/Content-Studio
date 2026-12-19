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


def test_confirmed_trace_links_survive_human_resumption(tmp_path, fake, monkeypatch):
    import json

    import content_studio.runtime as runtime

    monkeypatch.setattr(
        runtime, "trace_url", lambda invocation: f"https://example.test/{invocation}"
    )
    settings = Settings(
        _env_file=None,
        artifact_dir=tmp_path / "output",
        checkpoint_path=tmp_path / "run.sqlite",
        langsmith_tracing=True,
        langsmith_api_key="synthetic-test-key",
    )
    service = Studio(settings, fake)
    initial = PipelineState(topic="AI development", target_word_count=300)
    state, _ = service.run(initial.run_id, initial=initial)
    assert len(state.trace_links) == 1
    state, _ = service.run(initial.run_id, decision=ApprovalDecision(action="approve"))
    assert len(state.trace_links) == 2
    assert state.trace_links[-1] == state.trace_url
    manifest = json.loads((settings.artifact_dir / state.run_id / "execution.json").read_text())
    assert manifest["trace_links"] == state.trace_links
    service.close()
