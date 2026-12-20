from content_studio.agents.common import research_context
from content_studio.backend import Backend
from content_studio.schemas import FactReport
from content_studio.state import PipelineState
from content_studio.validation import citation_errors, validate_report


def review(state: PipelineState, backend: Backend, text: str, purpose: str) -> FactReport:
    report = backend.structured(
        "fact_checker",
        {
            "text": text,
            "research": research_context(state),
            "purpose": purpose,
        },
        FactReport,
    )
    return validate_report(report, text, state.research)


def run(state: PipelineState, backend: Backend, *, final: bool = False) -> dict:
    article = state.edited_article if final else state.draft
    text = article.markdown()
    report = review(state, backend, text, "Edited article" if final else "Writer draft")
    report.validation_errors.extend(citation_errors(text, state.research))
    notes = [*report.review_notes, *report.validation_errors]
    if not report.coverage_complete:
        notes.append(
            "Review could not verify complete factual coverage; simplify unsupported content."
        )
    notes.extend(
        f"{c.claim}: {c.explanation} Correction: {c.correction}"
        for c in report.factual_claims
        if c.classification != "supported"
    )
    return {
        "fact_reports": [*state.fact_reports, report],
        "review_notes": notes,
        "verification_status": "verified" if report.passed else "unverified",
        # Revisions must start from the most recent edited content, not an earlier draft.
        "draft": article,
    }
