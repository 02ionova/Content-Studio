from content_studio.agents.common import research_context
from content_studio.backend import Backend
from content_studio.schemas import FactReport
from content_studio.state import PipelineState
from content_studio.validation import citation_errors, validate_report


def review(state: PipelineState, backend: Backend, text: str, purpose: str) -> FactReport:
    payload = {"text": text, "research": research_context(state), "purpose": purpose}
    report = validate_report(
        backend.structured("fact_checker", payload, FactReport), text, state.research
    )
    if any("not an excerpt of the text" in error for error in report.validation_errors):
        # A malformed review is a reviewer problem, not an instruction to rewrite
        # the article. Retry once against the unchanged text, then fail normally.
        report = validate_report(
            backend.structured(
                "fact_checker",
                payload
                | {
                    "task": "The previous review included excerpts absent from text. "
                    "Review the entire supplied text again. Copy only actual contiguous "
                    "excerpts, never a summary or remembered sentence. Recheck all factual "
                    "assertions against evidence; do not approve merely to fix formatting.",
                },
                FactReport,
            ),
            text,
            state.research,
        )
    return report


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
