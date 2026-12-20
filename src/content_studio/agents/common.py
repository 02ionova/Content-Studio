"""Shared serialization and revision helpers."""

import re

from content_studio.state import PipelineState, Revision
from content_studio.validation import CITATION


def body_words(markdown: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", CITATION.sub("", markdown)))


def context(state: PipelineState) -> dict:
    return {
        "topic": state.topic,
        "audience": state.target_audience,
        "tone": state.tone,
        "target_word_count": state.target_word_count,
        "research": research_context(state),
    }


def research_context(state: PipelineState) -> dict | None:
    # Raw search notes may contain uncited text or paragraphs not selected as evidence.
    # Every writing/review role must use the same per-source evidence boundary.
    return state.research.model_dump(mode="json", exclude={"notes"}) if state.research else None


def word_budgets(weights: list[int], target: int) -> list[int]:
    """Allocate the full body budget while retaining each section's relative emphasis."""
    minimum = 30
    target = max(target, minimum * len(weights))
    remaining = target - minimum * len(weights)
    total = sum(max(1, weight) for weight in weights)
    allocated = [minimum + remaining * max(1, weight) // total for weight in weights]
    for index in range(target - sum(allocated)):
        allocated[index % len(allocated)] += 1
    return allocated


def rejected_claims(state: PipelineState) -> list[dict]:
    """Keep earlier corrections available so a later revision does not undo them."""
    findings = {}
    for report in state.fact_reports:
        for claim in report.factual_claims:
            if claim.classification != "supported":
                findings[claim.claim] = {
                    "claim": claim.claim,
                    "correction": claim.correction,
                    "explanation": claim.explanation,
                }
    return list(findings.values())


def history(state: PipelineState, article, stage: str):
    return [
        *state.draft_history,
        Revision(
            version=len(state.draft_history) + 1,
            stage=stage,
            article=article,
            feedback=[*state.review_notes, state.human_feedback]
            if state.human_feedback
            else state.review_notes,
        ),
    ]
