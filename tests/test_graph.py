from pathlib import Path

import pytest
from conftest import FakeBackend
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from content_studio.config import Settings
from content_studio.export import render_markdown
from content_studio.graph import build_graph
from content_studio.state import PipelineState


def setup_graph(tmp_path, backend=None, revisions=3, saver=None):
    graph = build_graph(
        backend or FakeBackend(),
        Settings(
            _env_file=None,
            artifact_dir=tmp_path,
            langsmith_tracing=False,
        ),
        saver or InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "test"}, "recursion_limit": 150}
    state = PipelineState(topic="AI development", target_word_count=300, max_revisions=revisions)
    return graph, config, state


def test_approval_is_required_and_publish_exports(tmp_path):
    graph, config, initial = setup_graph(tmp_path)
    paused = graph.invoke(initial.model_dump(), config)
    assert paused["__interrupt__"]
    assert not list(tmp_path.rglob("article.md"))
    assert paused["verification_status"] == "verified"
    result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["execution_status"] == "published"
    path = Path(result["artifact_path"])
    assert "APPROVED" in (path / "article.md").read_text()
    assert "## References" in result["final_markdown"]
    for name in ["seo_metadata.json", "research_sources.json", "fact_check_report.json"]:
        assert (path / name).is_file()


def test_rejection_saves_unpublished(tmp_path):
    graph, config, initial = setup_graph(tmp_path)
    graph.invoke(initial.model_dump(), config)
    result = graph.invoke(Command(resume={"action": "reject"}), config)
    assert result["execution_status"] == "rejected"
    assert list(tmp_path.rglob("unpublished.md"))
    assert not list(tmp_path.rglob("article.md"))


def test_actual_conditional_writer_revision(tmp_path):
    graph, config, initial = setup_graph(tmp_path, FakeBackend(fail_reviews=1))
    result = graph.invoke(initial.model_dump(), config)
    assert result["__interrupt__"]
    assert result["revision_count"] == 1
    assert result["events"].count("writer: Completed") == 2
    assert "fact_checker: Revision required" in result["events"]
    assert len(result["draft_history"]) == 3


@pytest.mark.parametrize("limit", [0, 1, 3])
def test_revision_limit_prevents_publication(tmp_path, limit):
    graph, config, initial = setup_graph(tmp_path, FakeBackend(fail_reviews=100), revisions=limit)
    result = graph.invoke(initial.model_dump(), config)
    assert result["execution_status"] == "unverified"
    assert result["revision_count"] == limit
    assert "__interrupt__" not in result
    assert not list(tmp_path.rglob("article.md"))


def test_editor_claims_rechecked(tmp_path):
    graph, config, initial = setup_graph(tmp_path, FakeBackend(editor_failure=True), revisions=1)
    result = graph.invoke(initial.model_dump(), config)
    assert result["execution_status"] == "unverified"
    assert "final_validation: Revision required" in result["events"]
    assert result["revision_count"] == 1


def test_seo_claims_rechecked(tmp_path):
    graph, config, initial = setup_graph(tmp_path, FakeBackend(seo_failure=True), revisions=0)
    result = graph.invoke(initial.model_dump(), config)
    assert result["execution_status"] == "unverified"
    assert "seo: Revision required" in result["events"]


def test_changes_resume_and_recheck(tmp_path):
    backend = FakeBackend()
    graph, config, initial = setup_graph(tmp_path, backend)
    graph.invoke(initial.model_dump(), config)
    changed = graph.invoke(
        Command(resume={"action": "changes", "feedback": "Simplify wording"}), config
    )
    assert changed["__interrupt__"]
    assert changed["revision_count"] == 1
    assert any(
        payload.get("human_feedback") == "Simplify wording"
        for role, payload in backend.calls
        if role == "writer"
    )
    approved = graph.invoke(Command(resume={"action": "approve"}), config)
    assert approved["execution_status"] == "published"


def test_invalid_approval_pauses_again(tmp_path):
    graph, config, initial = setup_graph(tmp_path)
    graph.invoke(initial.model_dump(), config)
    result = graph.invoke(Command(resume={"action": "changes", "feedback": ""}), config)
    assert result["__interrupt__"]
    assert result["approval_status"] == "pending"


def test_changes_at_limit_are_unpublished(tmp_path):
    graph, config, initial = setup_graph(tmp_path, revisions=0)
    graph.invoke(initial.model_dump(), config)
    result = graph.invoke(Command(resume={"action": "changes", "feedback": "Change tone"}), config)
    assert result["execution_status"] == "unverified"
    assert result["approval_status"] == "changes_requested"


def test_api_failure_is_safe_and_unpublished(tmp_path):
    graph, config, initial = setup_graph(tmp_path, FakeBackend(api_error=True))
    result = graph.invoke(initial.model_dump(), config)
    assert result["execution_status"] == "failed"
    assert "TimeoutError" in result["errors"][0]
    assert "Sensitive" not in result["errors"][0]
    assert not list(tmp_path.rglob("article.md"))


def test_export_refuses_unapproved_state():
    with pytest.raises(ValueError, match="explicit human approval"):
        render_markdown(PipelineState(topic="AI development"), approved=True)


def test_sqlite_checkpoint_survives_reconstruction(tmp_path):
    path = str(tmp_path / "checkpoints.sqlite")
    with SqliteSaver.from_conn_string(path) as saver:
        graph, config, initial = setup_graph(tmp_path, saver=saver)
        graph.invoke(initial.model_dump(), config)
    with SqliteSaver.from_conn_string(path) as saver:
        graph, _, _ = setup_graph(tmp_path, saver=saver)
        result = graph.invoke(Command(resume={"action": "approve"}), config)
    assert result["execution_status"] == "published"


def test_supported_review_cannot_bypass_forged_citations(tmp_path):
    class ForgedCitationBackend(FakeBackend):
        def structured(self, role, payload, schema):
            value = super().structured(role, payload, schema)
            if role == "writer" and hasattr(value, "markdown"):
                value.markdown = value.markdown.replace(
                    "https://example.com/a", "https://forged.test/"
                )
            return value

    graph, config, initial = setup_graph(tmp_path, ForgedCitationBackend(), revisions=0)
    result = graph.invoke(initial.model_dump(), config)
    assert result["execution_status"] == "unverified"
    assert "fact_checker: Revision required" in result["events"]
    assert not list(tmp_path.rglob("article.md"))
