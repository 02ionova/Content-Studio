"""Durable application service used by Streamlit and the real-example CLI."""

import sqlite3
from collections.abc import Callable
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from content_studio.backend import Backend, OpenAIBackend
from content_studio.config import Settings
from content_studio.export import save_artifacts
from content_studio.graph import build_graph
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState
from content_studio.tracing import lookup_trace


class Studio:
    def __init__(self, settings: Settings, backend: Backend | None = None):
        self.settings = settings
        settings.checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(settings.checkpoint_path), check_same_thread=False)
        self.graph = build_graph(
            backend or OpenAIBackend(settings), settings, SqliteSaver(self.connection)
        )

    def close(self):
        self.connection.close()

    def config(self, thread_id: str) -> dict:
        return {
            "configurable": {"thread_id": thread_id},
            "recursion_limit": 200,
            "metadata": {"content_studio_run_id": thread_id},
        }

    def snapshot(self, thread_id: str) -> tuple[PipelineState | None, bool]:
        snapshot = self.graph.get_state(self.config(thread_id))
        if not snapshot.values:
            return None, False
        state = PipelineState.model_validate(snapshot.values)
        return state, "human_approval" in snapshot.next

    def run(
        self,
        thread_id: str,
        *,
        initial: PipelineState | None = None,
        decision: ApprovalDecision | None = None,
        callback: Callable | None = None,
    ):
        config = self.config(thread_id)
        invocation_id = str(uuid4())
        config["run_id"] = invocation_id
        if initial is not None:
            initial.trace_id = invocation_id if self.settings.langsmith_tracing else None
            current = initial.model_dump(mode="json")
            operation = current
        else:
            state, paused = self.snapshot(thread_id)
            if not paused or not decision:
                raise ValueError("Only a paused human-approval checkpoint can be resumed")
            current = state.model_dump(mode="json")
            operation = Command(resume=decision.model_dump())
        for mode, payload in self.graph.stream(
            operation, config, stream_mode=["updates", "custom"]
        ):
            if mode == "updates":
                for name, update in payload.items():
                    if name != "__interrupt__" and isinstance(update, dict):
                        current.update(update)
                if callback:
                    callback(PipelineState.model_validate(current), None)
            elif callback:
                callback(PipelineState.model_validate(current), payload)
        state, paused = self.snapshot(thread_id)
        # A URL is shown only when LangSmith confirms the run exists remotely.
        if self.settings.langsmith_tracing and self.settings.langsmith_api_key:
            result = lookup_trace(invocation_id)
            update = {"trace_warning": result.warning}
            if result.url:
                update.update(
                    trace_url=result.url,
                    trace_id=invocation_id,
                    trace_links=[*state.trace_links, result.url],
                )
            self.graph.update_state(config, update)
            state, paused = self.snapshot(thread_id)
            if state.artifact_path:
                from pathlib import Path

                save_artifacts(
                    state,
                    Path(state.artifact_path),
                    approved=state.execution_status == "published",
                )
        return state, paused
