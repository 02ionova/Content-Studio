# Screenshot evidence

`homepage.png` is an actual Chromium screenshot of the running Streamlit application. It shows the missing-credentials state recorded during implementation. It is not a mockup.

Subsequent real Chromium QA captured the generated Article, Research, Outline, Fact-checking, SEO, and Exports views under the local `artifacts/live-validation/browser/` directory. Browser errors were empty, checkpoint restoration succeeded, and an unpublished Markdown download was checked. A full article LangSmith screenshot is still pending. The initial HTTP 403 was resolved by configuring the account’s AWS endpoint; a connectivity trace has been confirmed. See [live validation](../LIVE_VALIDATION.md).

The current interface places the live timeline immediately above the article. Run details and notifications are under **?**; supporting tabs are inside **Research & exports**. Local desktop/mobile redesign checks are in `artifacts/design-review/`.

After configuring the two API keys, start the app, generate an article, and note its Run ID. While agents run, capture `pipeline-running.png`. At the approval pause, run:

```bash
python -m playwright install chromium
python scripts/capture_screenshots.py --run-id RUN_ID
```

The script captures actual restored views as `article.png`, `research.png`, `outline.png`, `fact-checking.png`, and `seo.png`. The article view includes the approval controls when the restored run is paused. Capture the controls separately as `human-approval.png` if necessary. Capture a real revision state as `revision.png` only if a revision actually occurred.

In LangSmith, open the real trace, expand the graph/agent/LLM spans, and capture `langsmith-trace.png`, excluding credentials and confidential inputs. Include a separate resumed invocation if approval occurred in another trace. Record the shared Run ID and trace URL in `examples/trace_evidence.json`.

Embed additional screenshots in the root README only after the actual files exist. Never replace unavailable evidence with seeded or synthetic screenshots.
