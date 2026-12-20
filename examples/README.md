# Real example evidence

**Status: no human-approved example published.**

Credentials were absent during initial implementation. Subsequent paid QA generated actual drafts under the local, ignored `artifacts/live-validation/` directory, including a verified article waiting for human approval. LangSmith initially denied access because of a region mismatch; the AWS endpoint is now configured and a connectivity trace has been confirmed. This examples directory still contains no approved article or fabricated evidence. See [live validation](../docs/LIVE_VALIDATION.md).

After configuring `.env`, run from the repository root:

```bash
python scripts/run_example.py
```

This invokes all six real agents and pauses at a durable human-approval interrupt. Read `unpublished.md`, `research_sources.json`, `fact_check_report.json`, and `seo_metadata.json` before deciding. If the run failed verification, inspect those reports; it cannot be approved.

For a paused, verified run:

```bash
python scripts/run_example.py --resume RUN_ID --decision approve
```

Alternatively use `--decision reject`, or `--decision changes --feedback 'Describe the changes'`.

Approval creates `example_post.md` and `article.md`. `trace_evidence.json` records a confirmed authenticated LangSmith URL if remote upload could be verified. Open it in LangSmith and obtain a public sharing link or sanitized screenshot for the README. A missing URL is not trace evidence. Each resumed invocation is correlated by the same `content_studio_run_id` metadata.

The CLI records whether an actual live revision occurred. A live revision is not guaranteed. The deterministic revision demonstration is `tests/test_graph.py::test_actual_conditional_writer_revision`; its synthetic fixtures are never exported here as a generated example.
