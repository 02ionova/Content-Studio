"""Run the actual pipeline; publication requires a separate explicit resume command."""

import argparse
import json
from pathlib import Path

from content_studio.config import Settings
from content_studio.export import atomic_write, save_artifacts
from content_studio.runtime import Studio
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--topic", default="How AI Agents Are Transforming Modern Software Development"
    )
    parser.add_argument("--words", type=int, default=1000)
    parser.add_argument("--resume", metavar="RUN_ID")
    parser.add_argument("--decision", choices=["approve", "reject", "changes"])
    parser.add_argument("--feedback", default="")
    parser.add_argument("--output", type=Path, default=Path("examples"))
    args = parser.parse_args()
    settings = Settings()
    if problems := settings.problems():
        parser.error(" ".join(problems))
    if bool(args.resume) != bool(args.decision):
        parser.error("--resume and --decision must be supplied together")
    studio = Studio(settings)
    try:
        if args.resume:
            state, paused = studio.run(
                args.resume, decision=ApprovalDecision(action=args.decision, feedback=args.feedback)
            )
        else:
            initial = PipelineState(
                topic=args.topic, target_word_count=args.words, max_revisions=settings.max_revisions
            )
            print(f"Run ID: {initial.run_id}", flush=True)
            state, paused = studio.run(
                initial.run_id,
                initial=initial,
                callback=lambda state, event: print(
                    f"Stage: {event['stage']}" if event else f"Completed: {state.current_stage}",
                    flush=True,
                ),
            )
        save_artifacts(state, args.output, approved=state.execution_status == "published")
        if state.execution_status == "published":
            atomic_write(args.output / "example_post.md", state.final_markdown)
        atomic_write(
            args.output / "trace_evidence.json",
            json.dumps(
                {
                    "run_id": state.run_id,
                    "trace_id": state.trace_id,
                    "trace_url": state.trace_url,
                    "trace_links": state.trace_links,
                    "status": state.execution_status,
                    "awaiting_human_approval": paused,
                    "revision_count": state.revision_count,
                    "live_revision_observed": any("Revision required" in e for e in state.events),
                },
                indent=2,
            ),
        )
        print(
            f"Run ID: {state.run_id}\nStatus: {state.execution_status}\n"
            f"Trace: {state.trace_url or 'Remote upload has not been confirmed'}"
        )
        if paused:
            print(
                f"Review {args.output / 'unpublished.md'} and the JSON reports, then run:\n"
                f"python scripts/run_example.py --resume {state.run_id} --decision approve\n"
                "Use --decision reject or --decision changes --feedback '...' as appropriate."
            )
        elif state.execution_status != "published":
            print("No publication: inspect fact_check_report.json and execution.json.")
    finally:
        studio.close()


if __name__ == "__main__":
    main()
