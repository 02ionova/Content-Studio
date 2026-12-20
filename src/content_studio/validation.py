"""Deterministic citation checks supplement, rather than replace, factual review."""

import re

from content_studio.schemas import FactReport, ResearchCorpus

# Markdown permits balanced parentheses inside a URL, common in reference/wiki links.
URL_BODY = r"(?:[^\s()]|\([^()\s]*\))+"
CITATION = re.compile(r"\[(S[1-9][0-9]*)\]\((https?://" + URL_BODY + r")\)")
LINK = re.compile(r"\[[^\]]+\]\((" + URL_BODY + r")\)")


def citation_errors(markdown: str, research: ResearchCorpus) -> list[str]:
    known = {s.id: str(s.url) for s in research.sources}
    errors = []
    found = CITATION.findall(markdown)
    if not found:
        errors.append("Article must include inline [S1](https://source.example/path) citations.")
    for sid, url in found:
        if known.get(sid) != url:
            errors.append(f"Citation {sid} has an unknown ID or mismatched URL.")
    for url in LINK.findall(markdown):
        if url not in known.values():
            errors.append("Article contains a link outside the research corpus.")
    if len(re.findall(r"\[S[1-9][0-9]*\]", markdown)) != len(found):
        errors.append("Some source IDs lack a valid inline URL.")
    return list(dict.fromkeys(errors))


def validate_report(report: FactReport, text: str, research: ResearchCorpus) -> FactReport:
    errors = list(report.validation_errors)
    known = {s.id for s in research.sources}
    if not report.factual_claims:
        errors.append("Fact-checker did not identify any factual assertions to verify.")
    for claim in report.claims:
        if claim.claim not in text:
            errors.append("Fact-checker returned a claim that is not an exact excerpt of the text.")
        if claim.is_factual and claim.classification == "supported" and not claim.source_ids:
            errors.append("A supported factual claim has no evidence source IDs.")
        if not set(claim.source_ids) <= known:
            errors.append("Fact-checker referenced an unknown source ID.")
    return report.model_copy(update={"validation_errors": list(dict.fromkeys(errors))})
