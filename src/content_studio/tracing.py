"""LangSmith setup; credentials never become graph inputs or checkpoint fields."""

import os
from dataclasses import dataclass
from time import sleep

from langsmith import Client
from langsmith.run_trees import get_cached_client
from langsmith.utils import LangSmithAuthError, LangSmithConnectionError, LangSmithNotFoundError

from content_studio.config import Settings


def configure_tracing(settings: Settings) -> None:
    os.environ["LANGSMITH_TRACING"] = str(settings.langsmith_tracing).lower()
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    for name in ["langsmith_endpoint", "langsmith_workspace_id"]:
        if value := getattr(settings, name):
            os.environ[name.upper()] = value
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key.get_secret_value()


@dataclass(frozen=True)
class TraceResult:
    url: str | None = None
    warning: str | None = None


def trace_failure(exc: Exception) -> str:
    status = None
    cause = exc
    for _ in range(8):
        status = getattr(getattr(cause, "response", None), "status_code", None)
        if status is not None:
            break
        cause = cause.__cause__ or cause.__context__
        if cause is None:
            break
    if status in {401, 403} or isinstance(exc, LangSmithAuthError):
        return (
            "LangSmith denied access (401/403). Check LANGSMITH_API_KEY permissions, "
            "LANGSMITH_ENDPOINT region, and LANGSMITH_WORKSPACE_ID in .env. "
            "Article generation is separate; the remote trace is not confirmed."
        )
    if isinstance(exc, LangSmithConnectionError):
        return "LangSmith is unreachable. Check network access and LANGSMITH_ENDPOINT."
    if isinstance(exc, LangSmithNotFoundError):
        return "LangSmith could not find the uploaded run. Trace ingestion is not yet confirmed."
    return (
        "LangSmith trace confirmation failed. Check key read/write permissions, region, "
        "workspace, and connectivity. A local trace ID does not confirm upload."
    )


def lookup_trace(run_id: str) -> TraceResult:
    """Return a URL only after remote lookup; expose safe, separate tracing diagnostics."""
    try:
        get_cached_client().flush()
        client = Client(timeout_ms=5000)
        # Ingestion can finish before the run is visible in the read index.
        for attempt in range(4):
            try:
                url = client.read_run(run_id).url
                return TraceResult(
                    url=url, warning=None if url else "LangSmith returned no run URL."
                )
            except LangSmithNotFoundError:
                if attempt == 3:
                    raise
                sleep(0.5 * (2**attempt))
    except Exception as exc:
        return TraceResult(warning=trace_failure(exc))


def trace_url(run_id: str) -> str | None:
    """Compatibility helper for callers that only need the confirmed URL."""
    return lookup_trace(run_id).url
