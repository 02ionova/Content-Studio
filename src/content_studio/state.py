"""Shared, checkpointable state; no clients, credentials, or hidden mutable globals."""

from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

from content_studio.schemas import Article, FactReport, Outline, ResearchCorpus, SEOMetadata


class Revision(BaseModel):
    version: int
    stage: str
    article: Article
    feedback: list[str]


class PipelineState(BaseModel):
    run_id: str = Field(default_factory=lambda: str(uuid4()), pattern=r"^[0-9a-f-]{36}$")
    topic: str = Field(min_length=1, max_length=1000)
    target_audience: str = Field(default="Software developers", min_length=1, max_length=300)
    tone: str = Field(default="Clear and professional", min_length=1, max_length=200)
    target_word_count: int = Field(default=1000, ge=300, le=3000)
    max_revisions: int = Field(default=3, ge=0, le=8)
    research: ResearchCorpus | None = None
    outline: Outline | None = None
    draft: Article | None = None
    draft_history: list[Revision] = Field(default_factory=list)
    fact_reports: list[FactReport] = Field(default_factory=list)
    review_notes: list[str] = Field(default_factory=list)
    edited_article: Article | None = None
    seo: SEOMetadata | None = None
    revision_count: int = Field(default=0, ge=0)
    approval_status: Literal["pending", "approved", "rejected", "changes_requested"] = "pending"
    human_feedback: str = ""
    verification_status: Literal["unverified", "verified"] = "unverified"
    final_markdown: str = ""
    execution_status: str = "waiting"
    current_stage: str = "waiting"
    agent_status: dict[str, str] = Field(default_factory=dict)
    events: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    trace_id: str | None = None
    trace_url: str | None = None
    trace_warning: str | None = None
    trace_links: list[str] = Field(default_factory=list)
    artifact_path: str | None = None

    @field_validator("topic", "target_audience", "tone", mode="before")
    @classmethod
    def strip_brief(cls, value):
        return value.strip() if isinstance(value, str) else value
