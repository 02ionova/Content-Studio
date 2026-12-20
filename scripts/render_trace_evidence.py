"""Render a screenshot of sanitized remote trace data; never impersonate the LangSmith UI."""

import argparse
import json
from datetime import datetime
from html import escape
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", type=Path, default=Path("examples/marketing/trace_evidence.json")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("docs/screenshots/langsmith-trace-export.png")
    )
    args = parser.parse_args()
    evidence = json.loads(args.input.read_text())
    spans = evidence["spans"]
    root = next(span for span in spans if span["id"] == evidence["trace_id"])
    start = datetime.fromisoformat(root["start_time"])
    duration = root["duration_ms"]
    rows = []
    for span in spans:
        if span["parent_run_id"] != root["id"]:
            continue
        offset = (datetime.fromisoformat(span["start_time"]) - start).total_seconds() * 1000
        elapsed = span["duration_ms"] or 0
        rows.append(
            f'<tr><td>{escape(span["name"])}</td><td class="bar-cell">'
            f'<span style="left:{100 * offset / duration:.3f}%;'
            f'width:{max(0.5, 100 * elapsed / duration):.3f}%"></span></td>'
            f"<td>{elapsed / 1000:.2f}s</td><td>{escape(span['status'])}</td></tr>"
        )
    document = """<!doctype html><meta charset="utf-8"><style>
      * { box-sizing: border-box; } body { margin: 0; padding: 38px; background: #0c1015;
      color: #e6ebf0; font: 15px/1.5 -apple-system, BlinkMacSystemFont, sans-serif; }
      h1 { margin: 10px 0; font-size: 30px; letter-spacing: -.03em; }
      p { color: #a7b3c3; } .eyebrow { color: #63e4b7; font-size: 12px; letter-spacing: .12em; }
      .cards { display: flex; gap: 14px; margin: 24px 0; }
      .card { flex: 1; background: #141c25; border: 1px solid #29323e; border-radius: 12px;
      padding: 16px; } .card strong { display: block; font-size: 25px; }
      .card small { color: #9daaba; } table { width: 100%; border-collapse: collapse;
      background: #121820; } th,td { text-align: left; padding: 12px 14px;
      border-bottom: 1px solid #29323e; font-size: 13px; }
      th { color: #9daaba; font-size: 11px; text-transform: uppercase; }
      .bar-cell { width: 43%; position: relative; }
      .bar-cell span { position: absolute; top: 17px; height: 10px; background: #63e4b7;
      border-radius: 4px; min-width: 3px; }
      code { font-size: 12px; color: #c4d2da; } footer { color: #8c98a9; font-size: 12px;
      border-top: 1px solid #29323e; padding-top: 18px; margin-top: 24px; }
    </style>"""
    document += (
        '<div class="eyebrow">LANGSMITH · CONFIRMED REMOTE TRACE EXPORT</div>'
        "<h1>Marketing article · verified and awaiting approval</h1>"
        f"<p>Run <code>{escape(evidence['run_id'])}</code><br>"
        f"Trace <code>{escape(evidence['trace_id'])}</code></p>"
        '<div class="cards">'
        f'<div class="card"><strong>{len(spans)}</strong><small>Remote spans</small></div>'
        f'<div class="card"><strong>{duration / 1000:.1f}s</strong>'
        "<small>Pipeline duration</small></div>"
        f'<div class="card"><strong>{evidence["revision_count"]}</strong>'
        "<small>Article revisions</small></div>"
        f'<div class="card"><strong>{root["total_tokens"]:,}</strong>'
        "<small>Traced tokens</small></div>"
        "</div><table><thead><tr><th>Graph stage</th><th>Position within trace</th>"
        "<th>Duration</th><th>Trace status</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table><footer>Source: authenticated LangSmith API read. "
        "This is a local rendering of exported trace data, not the LangSmith web console. "
        "The approval interrupt is expected; no publication was performed. "
        f"All {len(spans)} spans, the authenticated trace URL, and the retrieval timestamp are in "
        "examples/marketing/trace_evidence.json. "
        "Inputs, outputs, credentials, and headers are omitted."
        "</footer>"
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 1100}, device_scale_factor=1)
        page.set_content(document)
        page.screenshot(path=str(args.output), full_page=True)
        browser.close()
    print(f"Trace export screenshot saved to {args.output}")


if __name__ == "__main__":
    main()
