from content_studio.presentation import pipeline_steps, timeline_html
from content_studio.state import PipelineState


def test_only_the_streamed_current_step_is_active():
    state = PipelineState(
        topic="AI",
        execution_status="running",
        current_stage="editor",
        events=[
            "researcher: Completed",
            "outliner: Completed",
            "writer: Completed",
            "fact_checker: Completed",
        ],
    )
    steps = pipeline_steps(state, {"stage": "final_validation", "status": "Running"})
    assert [s["stage"] for s in steps if s["kind"] == "active"] == ["final_validation"]
    assert next(s for s in steps if s["stage"] == "fact_checker")["kind"] == "complete"
    assert timeline_html(state).count('aria-current="step"') == 1


def test_new_revision_invalidates_previous_draft_downstream_checks():
    state = PipelineState(
        topic="AI",
        execution_status="running",
        current_stage="writer",
        events=[
            "researcher: Completed",
            "outliner: Completed",
            "writer: Completed",
            "fact_checker: Completed",
            "editor: Completed",
            "final_validation: Revision required",
        ],
    )
    steps = pipeline_steps(state, {"stage": "writer", "status": "Running"})
    assert next(s for s in steps if s["stage"] == "writer")["kind"] == "active"
    assert all(s["kind"] == "waiting" for s in steps[3:])
    state.events.append("writer: Completed")
    state.current_stage = "fact_checker"
    steps = pipeline_steps(state, {"stage": "fact_checker", "status": "Running"})
    assert all(s["kind"] == "waiting" for s in steps[4:])


def test_terminal_unverified_run_is_not_presented_as_running_or_complete():
    state = PipelineState(
        topic="AI",
        execution_status="unverified",
        current_stage="save_unpublished",
        revision_count=3,
        events=["researcher: Completed", "writer: Completed", "fact_checker: Revision required"],
    )
    steps = pipeline_steps(state)
    assert not any(s["kind"] == "active" for s in steps)
    assert next(s for s in steps if s["stage"] == "fact_checker")["kind"] == "review"
    assert next(s for s in steps if s["stage"] == "seo")["kind"] == "waiting"


def test_human_approval_is_the_current_step_after_all_automated_checks():
    state = PipelineState(
        topic="AI",
        execution_status="awaiting_approval",
        current_stage="human_approval",
        events=["seo: Completed"],
    )
    assert [s["stage"] for s in pipeline_steps(state) if s["kind"] == "active"] == [
        "human_approval"
    ]
