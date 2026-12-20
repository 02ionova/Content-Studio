from content_studio.agents.common import research_context
from content_studio.agents.fact_checker import review
from content_studio.backend import Backend
from content_studio.schemas import SEOMetadata
from content_studio.state import PipelineState


def run(state: PipelineState, backend: Backend) -> dict:
    seo = backend.structured(
        "seo",
        {
            "article": state.edited_article.model_dump(),
            "research": research_context(state),
        },
        SEOMetadata,
    )
    # SEO title and description are user-visible factual content and receive their own audit.
    metadata_text = "\n".join(
        f"{name}: {', '.join(value) if isinstance(value, list) else value}"
        for name, value in seo.model_dump().items()
    )
    report = review(state, backend, metadata_text, "SEO metadata")
    return {
        "seo": seo,
        "fact_reports": [*state.fact_reports, report],
        "review_notes": [
            *report.review_notes,
            *report.validation_errors,
            *[c.correction for c in report.factual_claims if c.classification != "supported"],
        ],
        "verification_status": "verified" if report.passed else "unverified",
    }
