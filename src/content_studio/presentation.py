"""Pure presentation helpers for the live pipeline; never infer fake progress."""

from html import escape

from content_studio.export import render_markdown
from content_studio.state import PipelineState

STEPS = [
    ("researcher", "Research"),
    ("outliner", "Outline"),
    ("writer", "Writing"),
    ("fact_checker", "Fact-check"),
    ("editor", "Editing"),
    ("final_validation", "Final review"),
    ("seo", "SEO"),
    ("human_approval", "Your review"),
]


def pipeline_steps(state: PipelineState | None = None, event: dict | None = None) -> list[dict]:
    recorded = {}
    positions = {}
    for index, entry in enumerate(state.events if state else []):
        name, separator, status = entry.partition(": ")
        if separator:
            recorded[name] = status
            positions[name] = index
    current = event["stage"] if event else state.current_stage if state else None
    if current == "prepare_approval":
        current = "human_approval"
    running = bool(event and event.get("status") == "Running") or bool(
        state and state.execution_status in {"running", "awaiting_approval"}
    )
    last_writer = positions.get("writer", -1)
    results = []
    for index, (name, label) in enumerate(STEPS):
        status = recorded.get(name, "Waiting")
        # A previous draft's later checks do not verify a newly revised draft.
        if index > 2 and (positions.get(name, -1) < last_writer or current == "writer" and running):
            status = "Waiting"
        kind = {"Completed": "complete", "Revision required": "review", "Failed": "failed"}.get(
            status, "waiting"
        )
        detail = {"complete": "Done", "review": "Needs revision", "failed": "Stopped"}.get(
            kind, "Waiting"
        )
        if name == "human_approval" and state:
            if state.approval_status == "approved":
                kind, detail = "complete", "Approved"
            elif state.approval_status == "rejected":
                kind, detail = "failed", "Rejected"
        if name == current and running:
            kind, detail = "active", "Your decision" if name == "human_approval" else "In progress"
        results.append({"stage": name, "label": label, "kind": kind, "detail": detail})
    return results


def timeline_html(state: PipelineState | None = None, event: dict | None = None) -> str:
    items = []
    for index, step in enumerate(pipeline_steps(state, event), 1):
        active = ' aria-current="step"' if step["kind"] == "active" else ""
        marker = "✓" if step["kind"] == "complete" else f"{index:02}"
        items.append(
            f'<li class="pipeline-step {step["kind"]}" data-stage="{step["stage"]}"'
            f' data-status="{step["kind"]}"{active}>'
            f'<span class="step-marker" aria-hidden="true">{marker}</span>'
            f'<span class="step-name">{escape(step["label"])}</span>'
            f'<span class="step-detail">{escape(step["detail"])}</span></li>'
        )
    return (
        '<div class="pipeline-shell"><ol class="pipeline-timeline" aria-label="Article pipeline">'
        + "".join(items)
        + "</ol></div>"
    )


def preview_markdown(state: PipelineState) -> str:
    """Keep publication labels in downloads, with a quiet badge in the preview instead."""
    return render_markdown(state).partition("\n\n")[2]


def article_badge(state: PipelineState | None) -> str:
    if not state or not (state.draft or state.edited_article):
        return ""
    if state.execution_status == "published":
        return "Published"
    if state.execution_status == "awaiting_approval":
        return "Ready for your review"
    return "Unpublished draft"
