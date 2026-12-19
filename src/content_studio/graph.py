"""Actual conditional LangGraph workflow with bounded revisions and approval interrupts."""

from functools import partial

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt
from langsmith import traceable
from pydantic import BaseModel, ValidationError

from content_studio.agents import editor, fact_checker, outliner, researcher, seo, writer
from content_studio.backend import Backend
from content_studio.config import Settings
from content_studio.export import render_markdown, save_artifacts
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState


def json_update(value):
    """Keep checkpoints portable; nested models are revalidated on node entry."""
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {key: json_update(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_update(item) for item in value]
    return value


AGENTS = ["researcher", "outliner", "writer", "fact_checker", "editor", "seo"]


def build_graph(backend: Backend, settings: Settings, checkpointer):
    graph = StateGraph(PipelineState)

    def guarded(name, function):
        operation = traceable(name=f"{name} agent operation")(function)

        @traceable(name=name)
        def execute(state: PipelineState):
            display = "fact_checker" if name == "final_validation" else name
            get_stream_writer()({"stage": name, "status": "Running"})
            try:
                update = json_update(operation(state, backend))
                failed_review = update.get("verification_status") == "unverified" and name in {
                    "fact_checker",
                    "final_validation",
                    "seo",
                }
                status = "Revision required" if failed_review else "Completed"
                return update | {
                    "current_stage": name,
                    "execution_status": "running",
                    "agent_status": state.agent_status | {display: status},
                    "events": [*state.events, f"{name}: {status}"],
                }
            except Exception as exc:
                # Avoid putting API payloads, headers, or secrets in UI/checkpoint diagnostics.
                error = (
                    f"{name} failed ({type(exc).__name__}). Check configuration, quota, "
                    "network access, source availability, and model output limits."
                )
                return {
                    "errors": [*state.errors, error],
                    "current_stage": name,
                    "execution_status": "failed",
                    "verification_status": "unverified",
                    "agent_status": state.agent_status | {display: "Failed"},
                    "events": [*state.events, f"{name}: Failed"],
                }

        return execute

    for name, module in [
        ("researcher", researcher),
        ("outliner", outliner),
        ("writer", writer),
        ("fact_checker", fact_checker),
        ("editor", editor),
        ("seo", seo),
    ]:
        graph.add_node(name, guarded(name, module.run))

    def final_validation(state, backend):
        update = fact_checker.run(state, backend, final=True)
        # Length failures follow the same bounded correction path as factual issues.
        if state.review_notes:
            report = update["fact_reports"][-1].model_copy(deep=True)
            report.validation_errors.extend(state.review_notes)
            update["fact_reports"] = [*state.fact_reports, report]
            update["review_notes"] = [*update["review_notes"], *state.review_notes]
            update["verification_status"] = "unverified"
        return update

    graph.add_node("final_validation", guarded("final_validation", final_validation))

    @traceable(name="Human approval")
    def approval(state: PipelineState):
        # Keep interrupt outside all try/except blocks; LangGraph must catch its control signal.
        value = interrupt(
            {
                "article": render_markdown(state),
                "seo": state.seo.model_dump(mode="json"),
                "revision_count": state.revision_count,
                "actions": ["approve", "reject", "changes"],
            }
        )
        try:
            decision = ApprovalDecision.model_validate(value)
        except ValidationError:
            return {
                "review_notes": ["Choose approve, reject, or changes with written feedback."],
                "approval_status": "pending",
            }
        status = {"approve": "approved", "reject": "rejected", "changes": "changes_requested"}[
            decision.action
        ]
        return {
            "approval_status": status,
            "human_feedback": decision.feedback,
            "execution_status": "running",
            "current_stage": "human_approval",
            "events": [*state.events, f"human_approval: {status}"],
            "verification_status": "unverified"
            if decision.action == "changes"
            else state.verification_status,
        }

    def prepare_approval(state: PipelineState):
        return {
            "execution_status": "awaiting_approval",
            "current_stage": "human_approval",
            "events": [*state.events, "human_approval: Waiting"],
        }

    graph.add_node("prepare_approval", prepare_approval)
    graph.add_edge("prepare_approval", "human_approval")
    graph.add_node("human_approval", approval)

    @traceable(name="Publish approved Markdown")
    def publish(state: PipelineState):
        directory = settings.artifact_dir / state.run_id
        save_artifacts(state, directory, approved=True)
        return {
            "final_markdown": render_markdown(state, approved=True),
            "artifact_path": str(directory),
            "execution_status": "published",
            "current_stage": "publish",
            "events": [*state.events, "publish: Completed"],
        }

    @traceable(name="Save unpublished draft")
    def unpublished(state: PipelineState):
        directory = settings.artifact_dir / state.run_id
        terminal = (
            "failed"
            if state.errors
            else ("rejected" if state.approval_status == "rejected" else "unverified")
        )
        saved = state.model_copy(update={"execution_status": terminal})
        save_artifacts(saved, directory)
        return {
            "artifact_path": str(directory),
            "execution_status": terminal,
            "current_stage": "save_unpublished",
            "events": [*state.events, f"save_unpublished: {terminal}"],
        }

    graph.add_node("publish", publish)
    graph.add_node("save_unpublished", unpublished)

    @traceable(name="Conditional transition")
    def next_or_save(state: PipelineState, next_stage: str):
        return "save_unpublished" if state.errors else next_stage

    @traceable(name="Fact-check revision decision")
    def after_review(state: PipelineState, next_stage: str):
        if state.errors:
            return "save_unpublished"
        if state.verification_status == "verified":
            return next_stage
        return "writer" if state.revision_count < state.max_revisions else "save_unpublished"

    @traceable(name="Approval transition")
    def after_approval(state: PipelineState):
        if state.approval_status == "approved" and state.verification_status == "verified":
            return "publish"
        if state.approval_status == "pending":
            return "human_approval"
        if state.approval_status == "changes_requested" and (
            state.revision_count < state.max_revisions
        ):
            return "writer"
        return "save_unpublished"

    graph.add_edge(START, "researcher")
    for node, next_stage in [
        ("researcher", "outliner"),
        ("outliner", "writer"),
        ("writer", "fact_checker"),
        ("editor", "final_validation"),
    ]:
        graph.add_conditional_edges(
            node, partial(next_or_save, next_stage=next_stage), [next_stage, "save_unpublished"]
        )
    for node, next_stage in [
        ("fact_checker", "editor"),
        ("final_validation", "seo"),
        ("seo", "prepare_approval"),
    ]:
        graph.add_conditional_edges(
            node,
            partial(after_review, next_stage=next_stage),
            [next_stage, "writer", "save_unpublished"],
        )
    graph.add_conditional_edges(
        "human_approval",
        after_approval,
        ["publish", "writer", "save_unpublished", "human_approval"],
    )
    graph.add_edge("publish", END)
    graph.add_edge("save_unpublished", END)
    return graph.compile(checkpointer=checkpointer)
