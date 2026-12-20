"""Actionable diagnostics from trusted messages, never raw provider payloads."""

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import ValidationError

MESSAGES = {
    "source_limit": (
        "Research exceeded the configured source limit. "
        "Start a new run with a narrower topic or increase MAX_SOURCES."
    ),
    "uncited_url": (
        "Research returned a URL absent from web-search citations. "
        "The source was rejected; start a new research run."
    ),
    "misaligned_evidence": (
        "Evidence must come from a passage citing its corresponding source. "
        "The extracted evidence did not match that source; start a new research run."
    ),
    "inexact_evidence": (
        "Evidence must be an exact excerpt of the cited research synthesis. "
        "The model changed the evidence text; start a new research run."
    ),
    "structured_response": (
        "Model refused or returned an incomplete structured response. "
        "Try a narrower topic and check the selected model's structured-output support."
    ),
    "research_incomplete": (
        "Research response was incomplete. Try a narrower topic and check output/tool limits."
    ),
    "output_limit": (
        "The response reached MAX_OUTPUT_TOKENS before completion. "
        "Increase MAX_OUTPUT_TOKENS or reduce the requested scope."
    ),
    "missing_citations": (
        "Insufficient web-search evidence: need at least two cited sources. "
        "Search did not return enough usable citations; try a more specific topic."
    ),
}


class PipelineDiagnostic(ValueError):
    """Only a fixed catalog entry can enter UI and persisted diagnostics."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(MESSAGES[code])


# Field names and rule descriptions are fixed; model values and arbitrary messages are omitted.
VALIDATION_FIELDS = {
    "sources",
    "id",
    "title",
    "url",
    "evidence",
    "published_at",
    "notes",
    "sections",
    "heading",
    "subsections",
    "key_claims",
    "source_ids",
    "target_words",
    "markdown",
    "claims",
    "claim",
    "classification",
    "explanation",
    "correction",
    "coverage_complete",
    "review_notes",
    "validation_errors",
    "meta_description",
    "slug",
    "primary_keyword",
    "secondary_keywords",
    "tags",
    "recommendations",
    "target_word_count",
}
VALIDATION_RULES = {
    "missing": "required field is missing",
    "string_too_short": "text is shorter than the minimum length",
    "string_too_long": "text exceeds the maximum length",
    "string_pattern_mismatch": "text does not match the required pattern",
    "too_short": "too few items or characters",
    "too_long": "too many items or characters",
    "url_parsing": "invalid URL",
    "url_scheme": "unsupported URL scheme",
    "literal_error": "value is outside the allowed choices",
    "int_parsing": "expected an integer",
    "greater_than_equal": "value is below the allowed minimum",
    "less_than_equal": "value exceeds the allowed maximum",
    "json_invalid": "response is not valid JSON",
}
CUSTOM_VALIDATION_RULES = {
    "Source IDs must be unique": "source IDs are duplicated",
    "Source URLs must be unique": "source URLs are duplicated",
    "Sources must use public URLs without embedded credentials": (
        "source URL must be public and must not contain credentials"
    ),
}


def validation_summary(exc: ValidationError) -> str:
    findings = []
    for error in exc.errors(include_input=False, include_url=False):
        path = []
        for part in error["loc"]:
            if isinstance(part, int):
                path.append(str(part))
            elif part in VALIDATION_FIELDS:
                path.append(part)
            else:
                path.append("field")
        rule = VALIDATION_RULES.get(error["type"], "invalid field value")
        if error["type"] == "value_error":
            reason = str(error.get("ctx", {}).get("error", ""))
            rule = CUSTOM_VALIDATION_RULES.get(reason, rule)
        findings.append(f"{'.'.join(path) or 'response'}: {rule}")
        if len(findings) == 5:
            break
    return "; ".join(findings)


def describe_failure(stage: str, exc: Exception) -> str:
    if isinstance(exc, PipelineDiagnostic):
        detail = f"[{exc.code}] {MESSAGES[exc.code]}"
    elif isinstance(exc, ValidationError):
        detail = (
            f"Model output failed schema validation: {validation_summary(exc)}. "
            "No article was published. This is a response-validation failure; "
            "it does not by itself indicate an API key or billing problem."
        )
    elif isinstance(exc, AuthenticationError):
        detail = "OpenAI authentication failed. Check OPENAI_API_KEY in .env and restart the app."
    elif isinstance(exc, PermissionDeniedError):
        detail = "OpenAI denied access. Check project permissions and access to the selected model."
    elif isinstance(exc, RateLimitError):
        if exc.code == "insufficient_quota":
            detail = "OpenAI API quota is exhausted. Check project billing and spending limits."
        else:
            detail = "OpenAI rate limit reached. Wait before retrying and check project API limits."
    elif isinstance(exc, (APITimeoutError, TimeoutError)):
        detail = (
            "The request timed out. Check connectivity or increase API_TIMEOUT before retrying."
        )
    elif isinstance(exc, APIConnectionError):
        detail = "Could not connect to OpenAI. Check internet access, proxy, and firewall settings."
    elif isinstance(exc, APIStatusError):
        detail = (
            "OpenAI rejected the request or encountered a service error. "
            "Check model/tool access and request settings; consult the provider trace if available."
        )
    else:
        detail = (
            "Unexpected internal failure. Inspect the provider trace if available; "
            "raw exception details are withheld to protect credentials and request content."
        )
    return f"{stage} failed ({type(exc).__name__}). {detail}"
