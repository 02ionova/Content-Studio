"""Configuration validation and safe, actionable startup diagnostics."""

from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4.1-mini"
    openai_research_model: str = "gpt-4.1-mini"
    openai_outliner_model: str | None = None
    openai_writer_model: str | None = None
    openai_fact_checker_model: str | None = None
    openai_editor_model: str | None = None
    openai_seo_model: str | None = None
    langsmith_api_key: SecretStr | None = None
    langsmith_tracing: bool = True
    langsmith_endpoint: str | None = None
    langsmith_workspace_id: str | None = None
    langsmith_project: str = "ai-content-studio"
    max_revisions: int = Field(default=3, ge=0, le=8)
    max_sources: int = Field(default=6, ge=2, le=12)
    max_output_tokens: int = Field(default=10000, ge=1000, le=24000)
    api_timeout: float = Field(default=120, gt=0, le=600)
    api_max_retries: int = Field(default=2, ge=0, le=5)
    max_web_calls: int = Field(default=5, ge=1, le=10)
    artifact_dir: Path = Path("artifacts")
    checkpoint_path: Path = Path("artifacts/checkpoints.sqlite")

    def model_for(self, role: str) -> str:
        return getattr(self, f"openai_{role}_model", None) or self.openai_model

    def problems(self) -> list[str]:
        problems = []
        if not self.openai_api_key:
            problems.append("Set OPENAI_API_KEY in .env to a billed OpenAI API project key.")
        if not self.langsmith_api_key:
            problems.append("Set LANGSMITH_API_KEY in .env for mandatory LangSmith tracing.")
        if not self.langsmith_tracing:
            problems.append("Set LANGSMITH_TRACING=true for assignment-compliant execution.")
        return problems
