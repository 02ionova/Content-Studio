"""LangSmith setup; credentials never become graph inputs or checkpoint fields."""

import os

from langsmith import Client
from langsmith.run_trees import get_cached_client

from content_studio.config import Settings


def configure_tracing(settings: Settings) -> None:
    os.environ["LANGSMITH_TRACING"] = str(settings.langsmith_tracing).lower()
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    for name in ["langsmith_endpoint", "langsmith_workspace_id"]:
        if value := getattr(settings, name):
            os.environ[name.upper()] = value
    if settings.langsmith_api_key:
        os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key.get_secret_value()


def trace_url(run_id: str) -> str | None:
    """Return a real authenticated trace URL, never invent a successful upload."""
    try:
        get_cached_client().flush()
        client = Client(timeout_ms=5000)
        return client.read_run(run_id).url
    except Exception:
        return None
