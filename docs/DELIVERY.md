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

**A human-approved example remains outstanding.** QA never grants publication
approval. The `examples/` directory does not yet contain a human-approved article.
Local generated artifacts are ignored by Git; they are evidence available on this
workstation, not files delivered to a fresh checkout.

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

## Remaining delivery actions

1. Review a verified real draft and explicitly approve or reject it.
2. If approved, include the actual article and reports in `examples/` using the
   documented example workflow; do not relabel an unverified draft as approved.
3. Capture a sanitized full LangSmith trace screenshot or configure a shareable link
   if the assignment requires evidence accessible to the teacher.
4. Commit and push the final source and approved evidence, then confirm current CI.

The original implementation-phase report described missing credentials. That is
historical: credentials have since been authorized and real service testing has run.
See Git history for that earlier report and the README for architecture and limitations.
