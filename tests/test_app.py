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
    assert any("Enter a topic" in warning.value for warning in app.warning)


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
    assert len(app.tabs) == 6
    assert any(button.label == "Approve and publish" for button in app.button)
    assert not list(tmp_path.rglob("article.md"))
