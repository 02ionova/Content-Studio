# Screenshot evidence

`homepage.png` is an actual Chromium screenshot of the running Streamlit application. It shows the missing-credentials state recorded during implementation. It is not a mockup.

A live article and LangSmith account were unavailable, so the remaining screenshots are not supplied.

After configuring the two API keys, start the app, generate an article, and note its Run ID. While agents run, capture `pipeline-running.png`. At the approval pause, run:

```bash
python -m playwright install chromium
python scripts/capture_screenshots.py --run-id RUN_ID
```

The script captures actual restored views as `article.png`, `research.png`, `outline.png`, `fact-checking.png`, and `seo.png`. The article view includes the approval controls when the restored run is paused. Capture the controls separately as `human-approval.png` if necessary. Capture a real revision state as `revision.png` only if a revision actually occurred.

In LangSmith, open the real trace, expand the graph/agent/LLM spans, and capture `langsmith-trace.png`, excluding credentials and confidential inputs. Include a separate resumed invocation if approval occurred in another trace. Record the shared Run ID and trace URL in `examples/trace_evidence.json`.

Embed additional screenshots in the root README only after the actual files exist. Never replace unavailable evidence with seeded or synthetic screenshots.
