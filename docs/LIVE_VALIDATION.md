# Live validation — December 20, 2026

The user authorized the existing `.env` credentials for real OpenAI/LangSmith testing,
with a total $7 spending allowance. No credentials were printed or committed. No article
was approved or published by QA. The results below distinguish generation from tracing.

## Subsequent AWS region fix

The user supplied a screenshot identifying `aws.smith.langchain.com` as their account host.
The local `.env` now specifies `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com`.
The same key returned HTTP 200. A small connectivity trace was then uploaded and confirmed
by remote lookup; see `artifacts/live-validation/aws-tracing.json`. No extra OpenAI generation
was used for this check. Earlier full article runs were sent to the wrong region, so their
remote traces are not claimed as recovered. A brief bounded retry now handles read-index delay.
The latest offline suite is **91 passed, 1 live test deselected**; Ruff checks pass.

## Observed results

| Check | Result | Local evidence |
|---|---|---|
| Reproduce marketing revision exhaustion | Observed on original writing/review behavior | `artifacts/live-validation/marketing-baseline/` |
| Real marketing article, 500 words requested | All six agents, final article review and SEO audit reached human approval; three revisions | `artifacts/live-validation/marketing-confirmed/` |
| Real code-review article, 300 words requested | All six agents, final review and SEO audit reached human approval; three revisions | `artifacts/live-validation/code-review-reasoned/` |
| Safe rejection of unverified drafts | Multiple earlier code-review runs stopped unpublished after the finite revision budget | `artifacts/live-validation/code-review*/` |
| Restore real paused run in Chromium | Passed; human approval controls present | `artifacts/live-validation/browser/result.json` |
| Six real browser views and Markdown download | Passed; no browser page errors; downloaded Markdown explicitly unpublished | `artifacts/live-validation/browser/` |
| Reconstruct service and reject verified code-review draft | Tested separately without publication | `artifacts/live-validation/code-review-rejected/` |
| LangSmith ingestion and lookup during original QA | Wrong-region HTTP 403; subsequently fixed as described above | `trace_warning` in saved state; `tracing-connectivity.json` |
| Secrets absent from QA JSON/Markdown | 234 files checked before final reporting; no key values found | Local credential scan |
| Deterministic suite | 89 passed, 1 paid live test deselected | `python -m pytest -m 'not live' -q` |
| Ruff lint and format | Passed | `python -m ruff check .`; `python -m ruff format --check .` |

The general opt-in Pytest live test still requires a confirmed remote LangSmith URL.
It is not claimed as passed while LangSmith denies access. Test backend fixtures are
not used as live article or screenshot evidence.

## Repairs exercised

- Research copies exact provider-cited evidence and URLs directly, without a second model
  call recopying passages. Invalid annotations are rejected and normalized URLs deduplicated.
- Model contexts exclude raw synthesis notes: author, outliner, editor and reviewer use the
  same per-source evidence boundary.
- Outline body budgets are normalized to the requested length. Earlier rejected claims and
  corrections persist in revision context.
- Local factual revisions use indexed replacements only for rejected excerpts; surrounding
  text and unaffected sections remain verbatim. Human/global feedback can still rewrite sections.
- Factual review distinguishes empirical assertions from neutral headings, slugs, tags and
  advice. Unsupported factual claims, unknown source IDs, invented excerpts and invalid
  citations still block publication. A review identifying no factual assertions also fails.
- The default mini-model factual reviewer uses low reasoning effort for semantic entailment,
  rather than demanding identical wording for an accurate paraphrase.
- SEO is audited as readable field values, avoiding JSON-escape excerpt mismatches.
- LangSmith failures have separate safe diagnostics and do not change the article's factual
  verdict or grant publication permission.

## Spend accounting

The QA-only harness is `scripts/verify_live.py`. Its shared persistent ledger is
`artifacts/live-validation/spend.json`. Only standard-tier GPT-5.4 mini is allowed.
Each outgoing request reserves the full 400k model context, configured output maximum and
maximum web calls at twice the published standard price before it is sent. Completed calls
settle from token usage plus web calls, still doubled. Unknown failed calls keep their full
reservation. SDK retries are disabled; any explicit transient retry receives a fresh reservation.
The OpenAI ledger ceiling is $6, leaving $1 of the user's allowance for tracing/estimation margin.
Concurrent script instances are not supported; deleting the ledger resets its local accounting.

At reporting time: **152 attempted requests**, approximately **$0.8007** for
completed OpenAI calls at published standard prices (cache discounts ignored), and
**$2.2554** charged to the conservative ledger including failed-request reservations.
These are local estimates, not an account billing statement; other user-started app calls
are outside this QA ledger. LangSmith rejected ingestion with 403, so no successful paid
trace upload is claimed.

Pricing checked against [GPT-5.4 mini](https://developers.openai.com/api/docs/models/gpt-5.4-mini)
and [OpenAI tools pricing](https://developers.openai.com/api/docs/pricing) on December 20, 2026.

## Inspect the real paused marketing run

QA checkpoints are separate from the ordinary app database. To inspect them:

```bash
source .venv/bin/activate
CHECKPOINT_PATH=artifacts/live-validation/checkpoints.sqlite \
ARTIFACT_DIR=artifacts/live-validation/runs \
python -m streamlit run app.py --server.port 8502
```

Open `http://localhost:8502`, enter Run ID `9c32a61e-0cc5-4c56-abb9-09d510e3e2db`,
and select **Restore checkpoint**. Review the article, source evidence and SEO before
making any publication decision. The code-review test was deliberately rejected after
its successful pause; its pre-rejection snapshot remains in `code-review-reasoned/state.json`.

## Original region issue and remaining evidence

The configured LangSmith API and the checked EU endpoint returned 403. Additional regional
credential probes were blocked by automatic approval review and were not executed. The user subsequently identified the AWS host, which was checked with the existing key and succeeded. Full article trace evidence remains to be captured on the corrected endpoint. Region URLs are documented in [LangSmith Cloud regions](https://docs.langchain.com/langsmith/cloud-regions).
No new account, billing plan, key, workspace or public sharing link was created by QA.

A successful generated article does not establish factual truth: evidence is cited search
synthesis, not independently fetched full pages. Human review and the approval interrupt
remain required. Bounded revision exhaustion remains a legitimate unpublished outcome.
