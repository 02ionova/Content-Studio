"""Local publishing and explicit unpublished exports with atomic file writes."""

import json
from pathlib import Path

from content_studio.state import PipelineState


def render_markdown(state: PipelineState, *, approved: bool = False) -> str:
    if approved and (
        state.approval_status != "approved" or state.verification_status != "verified"
    ):
        raise ValueError("Publishing requires verified content and explicit human approval")
    article = state.edited_article or state.draft
    if not article:
        return f"# {state.topic}\n\nUNPUBLISHED: No article was generated.\n"
    label = "APPROVED" if approved else f"UNPUBLISHED — {state.verification_status.upper()}"
    if not approved and state.approval_status == "rejected":
        label = "REJECTED — " + label
    refs = "\n".join(f"- [{s.id}] [{s.title}]({s.url})" for s in state.research.sources)
    return f"> {label}\n\n{article.markdown()}\n\n## References\n\n{refs}\n"


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def save_artifacts(state: PipelineState, directory: Path, *, approved: bool = False) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    markdown = render_markdown(state, approved=approved)
    atomic_write(directory / ("article.md" if approved else "unpublished.md"), markdown)
    outputs = {
        "research_sources.json": state.research.model_dump(mode="json") if state.research else {},
        "seo_metadata.json": state.seo.model_dump(mode="json") if state.seo else {},
        "fact_check_report.json": {
            "verification_status": state.verification_status,
            "reports": [
                r.model_dump(mode="json") | {"passed": r.passed} for r in state.fact_reports
            ],
            "revision_count": state.revision_count,
        },
        "execution.json": {
            "run_id": state.run_id,
            "status": "published" if approved else state.execution_status,
            "approval_status": state.approval_status,
            "trace_id": state.trace_id,
            "trace_url": state.trace_url,
            "trace_links": state.trace_links,
            "trace_warning": state.trace_warning,
            "events": state.events,
            "errors": state.errors,
        },
    }
    for name, value in outputs.items():
        atomic_write(directory / name, json.dumps(value, indent=2, ensure_ascii=False))
    return directory
