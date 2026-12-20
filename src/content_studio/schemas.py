"""Validated contracts for evidence, articles, reviews, and approval."""

from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, HttpUrl, WithJsonSchema, field_validator, model_validator

# Keep full local HttpUrl validation while avoiding the unsupported JSON Schema uri format.
SourceURL = Annotated[
    HttpUrl,
    WithJsonSchema(
        {
            "type": "string",
            "pattern": r"^https?://",
            "minLength": 1,
            "maxLength": 2083,
        }
    ),
]


class Source(BaseModel):
    id: str = Field(pattern=r"^S[1-9][0-9]*$")
    title: str = Field(min_length=1)
    url: SourceURL
    evidence: str = Field(min_length=10)
    published_at: str | None = None

    @field_validator("url")
    @classmethod
    def public_url(cls, value: HttpUrl) -> HttpUrl:
        host = urlparse(str(value)).hostname or ""
        if host in {"localhost", "127.0.0.1", "::1"} or value.username or value.password:
            raise ValueError("Sources must use public URLs without embedded credentials")
        return value


class ResearchCorpus(BaseModel):
    sources: list[Source] = Field(min_length=2, max_length=12)
    notes: str

    @model_validator(mode="after")
    def unique_sources(self):
        if len({s.id for s in self.sources}) != len(self.sources):
            raise ValueError("Source IDs must be unique")
        if len({str(s.url) for s in self.sources}) != len(self.sources):
            raise ValueError("Source URLs must be unique")
        return self


class OutlineSection(BaseModel):
    heading: str
    subsections: list[str]
    key_claims: list[str]
    source_ids: list[str] = Field(min_length=1)
    target_words: int = Field(ge=30)


class Outline(BaseModel):
    title: str
    sections: list[OutlineSection] = Field(min_length=1, max_length=12)


class ArticleSection(BaseModel):
    heading: str
    markdown: str = Field(min_length=1)


class ClaimReplacement(BaseModel):
    claim_index: int = Field(
        ge=0, description="Index of a rejected excerpt supplied by the application"
    )
    replacement: str = Field(description="Evidence-supported replacement, or empty to remove it")


class SectionPatch(BaseModel):
    replacements: list[ClaimReplacement] = Field(min_length=1, max_length=50)


class ArticleTitle(BaseModel):
    title: str = Field(min_length=1)


class Article(BaseModel):
    title: str = Field(min_length=1)
    sections: list[ArticleSection] = Field(min_length=1, max_length=16)

    def markdown(self) -> str:
        return f"# {self.title}\n\n" + "\n\n".join(
            f"## {s.heading}\n\n{s.markdown}" for s in self.sections
        )


class ClaimReview(BaseModel):
    claim: str = Field(min_length=1)
    is_factual: bool = Field(
        default=True,
        description="True for an externally verifiable assertion, including factual implications. "
        "False only for a neutral heading, topical metadata, or advice with no factual assertion.",
    )
    source_ids: list[str]
    classification: Literal["supported", "partially_supported", "contradicted", "unsupported"]
    explanation: str
    correction: str


class FactReport(BaseModel):
    claims: list[ClaimReview] = Field(min_length=1)
    coverage_complete: bool
    review_notes: list[str]
    # Deterministic validation findings are added by the application, never trusted from the model.
    validation_errors: list[str] = Field(default_factory=list)

    @property
    def factual_claims(self) -> list[ClaimReview]:
        return [claim for claim in self.claims if claim.is_factual]

    @property
    def passed(self) -> bool:
        return (
            self.coverage_complete
            and not self.validation_errors
            and bool(self.factual_claims)
            and all(c.classification == "supported" for c in self.factual_claims)
        )


class SEOMetadata(BaseModel):
    title: str = Field(min_length=5, max_length=100)
    meta_description: str = Field(min_length=30, max_length=170)
    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    primary_keyword: str = Field(min_length=1)
    secondary_keywords: list[str] = Field(min_length=1)
    tags: list[str] = Field(min_length=1)
    recommendations: list[str]


class ApprovalDecision(BaseModel):
    action: Literal["approve", "reject", "changes"]
    feedback: str = Field(default="", max_length=5000)

    @model_validator(mode="after")
    def feedback_for_changes(self):
        if self.action == "changes" and not self.feedback.strip():
            raise ValueError("Please describe the requested changes")
        return self
