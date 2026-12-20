from pathlib import Path

from streamlit.testing.v1 import AppTest

from content_studio.state import PipelineState


def test_homepage_and_required_topic(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    assert not app.exception
    assert app.title[0].value == "AI Content Studio"
    app.button[0].click().run()
    assert not app.exception
    assert app.session_state["notice"] == "Enter a topic to begin."
    assert not app.warning


def test_real_ui_renders_test_state_without_publishing(tmp_path, fake):
    # This fixture is explicitly synthetic; it is not used as live example/screenshot evidence.
    from langgraph.checkpoint.memory import InMemorySaver

    from content_studio.config import Settings
    from content_studio.graph import build_graph

    graph = build_graph(fake, Settings(_env_file=None, artifact_dir=tmp_path), InMemorySaver())
    initial = PipelineState(topic="AI development", target_word_count=300)
    result = graph.invoke(initial.model_dump(), {"configurable": {"thread_id": "ui-test"}})
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
    app.session_state["result"] = PipelineState.model_validate(result)
    app.session_state["paused"] = True
    app.session_state["thread_id"] = initial.run_id
    app.run(timeout=30)
    assert not app.exception
    assert len(app.tabs) == 5
    assert not app.metric
    assert not app.warning
    assert any(button.label == "Approve and publish" for button in app.button)
    assert not list(tmp_path.rglob("article.md"))


def test_approval_button_publishes_only_after_user_action(tmp_path, fake):
    from content_studio.config import Settings
    from content_studio.runtime import Studio

    settings = Settings(
        _env_file=None,
        artifact_dir=tmp_path / "out",
        checkpoint_path=tmp_path / "ui.sqlite",
        langsmith_tracing=False,
    )
    studio = Studio(settings, fake)
    initial = PipelineState(topic="AI development", target_word_count=300)
    state, paused = studio.run(initial.run_id, initial=initial)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
    app.session_state["studio"] = studio
    app.session_state["result"] = state
    app.session_state["paused"] = paused
    app.session_state["thread_id"] = initial.run_id
    app.run(timeout=30)
    assert not list(tmp_path.rglob("article.md"))
    next(button for button in app.button if button.label == "Approve and publish").click()
    app.run(timeout=30)
    assert not app.exception
    assert app.session_state["result"].execution_status == "published"
    assert list(tmp_path.rglob("article.md"))
    studio.close()


def test_ui_change_feedback_resumes_writer_then_rejection(tmp_path, fake):
    from content_studio.config import Settings
    from content_studio.runtime import Studio

    settings = Settings(
        _env_file=None,
        artifact_dir=tmp_path / "out",
        checkpoint_path=tmp_path / "ui.sqlite",
        langsmith_tracing=False,
    )
    studio = Studio(settings, fake)
    initial = PipelineState(topic="AI development", target_word_count=300)
    state, paused = studio.run(initial.run_id, initial=initial)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
    app.session_state["studio"] = studio
    app.session_state["result"] = state
    app.session_state["paused"] = paused
    app.session_state["thread_id"] = initial.run_id
    app.run(timeout=30)
    next(area for area in app.text_area if area.label == "Requested changes").input(
        "Simplify the text"
    )
    next(button for button in app.button if button.label == "Request changes").click()
    app.run(timeout=30)
    assert not app.exception
    assert app.session_state["result"].revision_count == 1
    assert app.session_state["paused"]
    next(button for button in app.button if button.label == "Reject article").click()
    app.run(timeout=30)
    assert not app.exception
    assert app.session_state["result"].execution_status == "rejected"
    assert not list(tmp_path.rglob("article.md"))
    studio.close()


def test_failed_run_keeps_notices_in_help_without_main_alerts():
    state = PipelineState(
        topic="AI in marketing",
        current_stage="save_unpublished",
        execution_status="unverified",
        revision_count=3,
        max_revisions=3,
        review_notes=["A factual assertion still needs evidence."],
        trace_warning="A trace upload has not been confirmed.",
        events=["researcher: Completed", "writer: Completed", "fact_checker: Revision required"],
    )
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
    app.session_state["result"] = state
    app.run(timeout=30)
    assert not app.exception
    assert not app.warning
    assert not app.error
    assert not app.info
    assert not app.metric
    assert any("correction budget was used up" in item.value for item in app.markdown)
    assert any("A factual assertion still needs evidence" in item.value for item in app.markdown)
    assert not any(button.label == "Approve and publish" for button in app.button)


def test_streamed_generation_reuses_timeline_and_article_without_duplicate_widgets(
    tmp_path, fake, monkeypatch
):
    import content_studio.runtime as runtime
    from content_studio.config import Settings

    original = runtime.Studio
    settings = Settings(
        _env_file=None,
        artifact_dir=tmp_path / "out",
        checkpoint_path=tmp_path / "ui.sqlite",
        langsmith_tracing=False,
    )
    monkeypatch.setattr(runtime, "Studio", lambda ignored: original(settings, fake))
    monkeypatch.setattr(Settings, "problems", lambda self: [])
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run()
    next(area for area in app.text_area if area.label == "Topic *").input("AI development")
    app.slider[0].set_value(300)
    next(button for button in app.button if button.label == "Generate Article").click()
    app.run(timeout=30)
    assert not app.exception
    assert app.session_state["paused"]
    assert app.session_state["result"].verification_status == "verified"
    assert not app.metric
    assert not app.warning
    app.session_state["studio"].close()
