# Delivery report — December 20, 2026

## Current status

The six-agent application is implemented and has been exercised against real OpenAI
responses. Real marketing and code-review drafts have previously reached the human
approval gate with SEO metadata. SQLite checkpoint restoration and rejection have
also been verified. The current Streamlit interface has a live eight-step timeline,
article preview, supporting tabs, and a compact run-details menu.

The LangSmith region mismatch is fixed: the account uses the AWS endpoint. Full
article-run trace URLs were remotely confirmed during the latest QA, including runs
that correctly ended unpublished. A confirmed trace does not imply a verified article.

**The produced-post and trace deliverables are committed under `examples/marketing/`.**
The actual post retains its verified/unpublished label. Its sources, SEO, reviews,
execution history, and sanitized remote trace data are included. Current application
screenshots and a visualization of the exported trace are in `docs/screenshots/`.
QA never grants publication approval. Private checkpoints and other local generated
artifacts remain ignored by Git.

## Implementation and validation

- Six separately prompted agents run through actual LangGraph conditional edges.
- Research evidence comes from provider-cited search synthesis with checked source
  IDs and URLs; it is not independently fetched full-page evidence.
- Typed state, retained draft history, bounded factual revisions, post-edit and SEO
  factual review, and explicit human approval protect the publication path.
- Writer sections have measured word budgets and one bounded expansion request for
  a severely short section. Additional model calls still incur API usage.
- A length-breaking edit is retained in history but rejected when the original draft
  already meets the length bounds. The retained draft still gets final factual review.
- Earlier rejected claims reach the editor. Local corrections to already edited prose
  do not invoke another editorial rewrite, and factual validation still follows.
- A report with invented excerpts gets one retry against the unchanged article;
  persistent invalid reports and unsupported factual assertions still block publication.
- **114 offline tests pass; one opt-in paid test is deselected.** Ruff lint and format
  checks pass, and `pip check` reports no broken requirements. Historical CI evidence
  is linked from the README; this does not assert that the current unpushed changes
  have run in remote CI.
- Chromium checks verified the timeline layout at screen widths from 320 to 1920
  pixels, correct active-stage highlighting, checkpoint restoration, and downloads.

Real 1000-word QA first exposed short drafts, malformed reviewer excerpts, and
unsupported embellishments. Those failed runs were saved unpublished, with confirmed
traces. The latest marketing run reached human approval with 903 body words, populated SEO, two revisions, and a confirmed trace. See [live validation](LIVE_VALIDATION.md) for run-specific outcomes and costs.
Passing synthetic tests is not a guarantee of success for every real topic.

## Run and inspect

```bash
source .venv/bin/activate
python -m streamlit run app.py
```

Keep the configured `.env` private; never overwrite it with `.env.example` during an
upgrade. Both provider keys and the account's LangSmith endpoint must be configured.
Use **?** for the Run ID, review findings, revision counts, and confirmed trace links.
Use **Research & exports** to inspect evidence, factual findings, SEO, and downloads.

```bash
python -m pytest -m 'not live' -q
ruff check .
ruff format --check .
python -m pip check
```

Paid QA uses `scripts/verify_live.py` and its persistent local spend ledger. It cannot
automatically approve articles. The ledger does not include app requests started
separately by the user. See [live validation](LIVE_VALIDATION.md).

## Review and publication

The required example and trace evidence are supplied. A teacher can inspect the
committed Markdown, JSON, trace visualization, and app screenshots without the local
SQLite database. The authenticated LangSmith link needs workspace permission; no
public sharing permission has been created. A human can separately approve or reject
the paused article. That bonus gate remains deliberately pending.

The later electric-versus-diesel UI run exhausted three revisions, with an invalid
reviewer excerpt and a partially supported inference. It is not presented as a
successful example. Additional topics can still expose evidence-attribution and
review-consistency problems; see the live-validation limitations.

The original implementation-phase report described missing credentials. That is
historical: credentials have since been authorized and real service testing has run.
See Git history for that earlier report and the README for architecture and limitations.
