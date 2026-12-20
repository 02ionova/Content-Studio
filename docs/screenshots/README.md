# Current screenshot evidence

All application screenshots were captured from the running Streamlit app in Chromium
on December 20, 2026. Generated views restore real run
`24a9ad06-588c-476d-890e-f9f758bfc40c`, a verified 903-word marketing article waiting
for human approval. The brief fields were populated with that run's actual topic and
audience for the captures. No generation or publication was submitted.

| Image | Content |
|---|---|
| [homepage.png](homepage.png) | Current dark interface before restoring an article |
| [article.png](article.png) | Responsive timeline, active review step, and generated article |
| [research.png](research.png) | Actual provider-cited corpus and evidence |
| [outline.png](outline.png) | Actual section budgets, claims, and source associations |
| [fact-checking.png](fact-checking.png) | Recorded reviews and revision history |
| [seo.png](seo.png) | Actual fact-checked SEO fields |
| [human-approval.png](human-approval.png) | Approve, request changes, and reject controls |
| [exports.png](exports.png) | Markdown and structured JSON downloads |
| [article-mobile.png](article-mobile.png) | Mobile layout of the same restored run |
| [langsmith-trace-export.png](langsmith-trace-export.png) | Local visualization of a confirmed remote trace export |

The trace image is explicitly **not a screenshot of the LangSmith web console**.
It is rendered from [sanitized authenticated API data](../../examples/marketing/trace_evidence.json),
including real stage timings and repeated Writer visits. All 123 retrieved spans are
in the JSON; its authenticated URL requires workspace access. No key, header, raw
prompt, or response payload is included.

## Recreate app screenshots

Start the app against a database containing the actual run to inspect, then:

```bash
python -m playwright install chromium
python scripts/capture_screenshots.py --url http://127.0.0.1:8501 --run-id RUN_ID --topic "ACTUAL TOPIC" --audience "ACTUAL AUDIENCE" --output docs/screenshots
```

A fresh clone includes exported evidence but no private checkpoints. Generate your own
run to capture a new one; do not seed fabricated article data. The capture script only
restores state and navigates; it never generates or approves content.

To render the committed trace data without making API calls:

```bash
python scripts/render_trace_evidence.py
```
