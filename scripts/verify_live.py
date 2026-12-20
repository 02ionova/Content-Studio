"""Run paid QA with a persistent spend ledger; never automatically approve articles.

Rates checked 2026-12-20: https://developers.openai.com/api/docs/models/gpt-5.4-mini
and https://developers.openai.com/api/docs/pricing. Only that model is permitted here.
The $6 API ceiling leaves $1 of the user's $7 allowance for tracing/estimation margin.
Do not run multiple instances against the same ledger concurrently.
"""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace

from openai import APIStatusError

from content_studio.backend import OpenAIBackend
from content_studio.config import Settings
from content_studio.diagnostics import describe_failure
from content_studio.export import atomic_write, save_artifacts
from content_studio.runtime import Studio
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState

ROOT = Path("artifacts/live-validation")


class SpendLedger:
    def __init__(self, path):
        self.path = path
        self.data = (
            json.loads(path.read_text())
            if path.exists()
            else {
                "api_ceiling_usd": 6.0,
                "pricing_checked": "2026-12-20",
                "pricing_source": "https://developers.openai.com/api/docs/pricing",
                "calls": [],
            }
        )

    def write(self):
        atomic_write(self.path, json.dumps(self.data, indent=2))

    def reserve(self, kwargs):
        if kwargs["model"] not in {"gpt-5.4-mini", "gpt-5.4-mini-2026-03-17"}:
            raise ValueError("QA cost guard only supports the verified gpt-5.4-mini rates")
        # Reserve full 400k model context, configured output, and all allowed tool calls.
        # Double the published standard price, ignoring cache discounts, for extra margin.
        tools = kwargs.get("max_tool_calls", 0)
        reserve = 2 * (
            400_000 * 0.75 / 1e6 + kwargs["max_output_tokens"] * 4.5 / 1e6 + tools * 0.01
        )
        used = sum(c["charged_upper_estimate_usd"] for c in self.data["calls"])
        if used + reserve > self.data["api_ceiling_usd"]:
            raise ValueError("QA budget exhausted; no request was sent")
        entry = {
            "number": len(self.data["calls"]) + 1,
            "charged_upper_estimate_usd": reserve,
            "status": "reserved",
        }
        self.data["calls"].append(entry)
        self.write()
        return entry

    def complete(self, entry, response):
        usage = response.usage
        if usage is not None:
            searches = sum(item.type == "web_search_call" for item in response.output)
            estimate = (usage.input_tokens * 0.75 + usage.output_tokens * 4.5) / 1e6
            estimate += searches * 0.01
            entry.update(
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                web_search_calls=searches,
                estimated_standard_usd=estimate,
                charged_upper_estimate_usd=2 * estimate,
            )
        entry["status"] = "completed"
        self.write()
        print(
            f"API call {entry['number']} completed; guarded estimate "
            f"${sum(c['charged_upper_estimate_usd'] for c in self.data['calls']):.4f}",
            flush=True,
        )


class BudgetedResponses:
    def __init__(self, responses, ledger):
        self.responses = responses
        self.ledger = ledger

    def invoke(self, method, kwargs):
        kwargs["service_tier"] = "default"
        for attempt in range(2):
            entry = self.ledger.reserve(kwargs)
            try:
                response = getattr(self.responses, method)(**kwargs)
            except APIStatusError as exc:
                entry.update(status="provider_error", http_status=exc.status_code)
                self.ledger.write()
                if attempt == 0 and exc.status_code >= 500:
                    print(
                        "Temporary provider error; retrying with a separate budget reservation.",
                        flush=True,
                    )
                    continue
                raise
            self.ledger.complete(entry, response)
            atomic_write(
                ROOT / f"response-{entry['number']:03d}.json",
                response.model_dump_json(indent=2, warnings=False),
            )
            return response

    def create(self, **kwargs):
        return self.invoke("create", kwargs)

    def parse(self, **kwargs):
        return self.invoke("parse", kwargs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--topic", default="How AI agents could help in marketing")
    parser.add_argument("--audience", default="Entrepreneurs")
    parser.add_argument("--words", type=int, default=500)
    parser.add_argument("--resume")
    parser.add_argument("--decision", choices=["changes", "reject"])
    parser.add_argument("--feedback", default="")
    args = parser.parse_args()
    if not args.name.replace("-", "").isalnum():
        parser.error("--name must be a simple alphanumeric label")
    if bool(args.resume) != bool(args.decision):
        parser.error("--resume and --decision must be supplied together")
    ROOT.mkdir(parents=True, exist_ok=True)
    settings = Settings(
        api_max_retries=0,
        max_output_tokens=6000,
        checkpoint_path=ROOT / "checkpoints.sqlite",
        artifact_dir=ROOT / "runs",
    )
    # Use one priced model for every role; do not silently incur an override's unknown cost.
    if any(
        settings.model_for(role) != "gpt-5.4-mini"
        for role in ["outliner", "writer", "fact_checker", "editor", "seo"]
    ):
        parser.error("QA requires gpt-5.4-mini for all roles")
    backend = OpenAIBackend(settings)
    if backend.client.base_url.host != "api.openai.com":
        parser.error("QA only sends OpenAI credentials to api.openai.com")
    ledger = SpendLedger(ROOT / "spend.json")
    backend.client = SimpleNamespace(responses=BudgetedResponses(backend.client.responses, ledger))
    studio = Studio(settings, backend)
    try:
        initial = (
            None
            if args.resume
            else PipelineState(
                topic=args.topic,
                target_audience=args.audience,
                target_word_count=args.words,
                max_revisions=settings.max_revisions,
            )
        )
        run_id = args.resume or initial.run_id
        print(f"Run ID: {run_id}", flush=True)
        state, paused = studio.run(
            run_id,
            initial=initial,
            decision=ApprovalDecision(action=args.decision, feedback=args.feedback)
            if args.resume
            else None,
            callback=lambda state, event: print(
                f"Stage: {event['stage']}"
                if event
                else f"Completed: {state.current_stage}; revisions={state.revision_count}",
                flush=True,
            ),
        )
        destination = ROOT / args.name
        save_artifacts(state, destination, approved=False)
        atomic_write(destination / "state.json", state.model_dump_json(indent=2))
        atomic_write(
            destination / "summary.json",
            json.dumps(
                {
                    "run_id": run_id,
                    "paused": paused,
                    "status": state.execution_status,
                    "verification": state.verification_status,
                    "errors": state.errors,
                    "review_notes": state.review_notes,
                    "trace_url": state.trace_url,
                },
                indent=2,
            ),
        )
        print(f"Status: {state.execution_status}; paused={paused}; trace={state.trace_url}")
        for error in state.errors:
            print(error)
        for note in state.review_notes:
            print(note)
    except Exception as exc:
        print(describe_failure("QA", exc))
        raise SystemExit(1) from None
    finally:
        studio.close()


if __name__ == "__main__":
    main()
