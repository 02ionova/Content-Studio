# Live validation — December 20, 2026

The user authorized the existing `.env` credentials for real OpenAI/LangSmith testing,
with a total $7 spending allowance. No credentials were printed or committed. No article
was approved or published by QA. The results below distinguish generation from tracing.

## Latest 1000-word validation

Run `24a9ad06-588c-476d-890e-f9f758bfc40c` used the same marketing topic and
Entrepreneurs audience as the failing UI run. It reached **awaiting_approval**, with
**903 body words**, **two revisions**, populated SEO, verified article and SEO reviews,
and a remotely confirmed full LangSmith trace without a trace warning. Nothing was
approved or published automatically.

Local evidence: `artifacts/live-validation/marketing-grounded-length-fixed/` contains
`state.json`, `summary.json`, `unpublished.md`, `seo_metadata.json`, factual reports,
and research sources. The summary contains the confirmed trace URL. The original artifacts remain local. The actual generated post, sources, SEO, reviews,
execution history, and sanitized full-trace export have now also been copied into
`examples/marketing/` for the assignment. They retain their unpublished status.

Two earlier 1000-word probes, `marketing-length-fixed` and
`marketing-length-review-fixed`, stopped unpublished. They exposed invented reviewer
excerpts and factual embellishments after the initial length repair. They are retained
as failed evidence; a successful subsequent run does not erase those outcomes.

Changes exercised: explicit section word bounds, bounded expansion of a short section,
editor length protection, earlier factual corrections in editor context, no repeated
editor rewrite after local factual patches, a bounded retry for invented reviewer
excerpts, and clearer distinctions between advice and empirical outcomes. Final factual
and SEO reviews still run; neither unsupported facts nor invalid citations are waived.

After these probes, the shared QA ledger has **227 attempted requests** since its
creation, **$1.3345** estimated standard-price completed usage and **$3.3230** charged
to the conservative ledger, including earlier failed-request reservations. The three
new probes added about **$0.5338** of standard-price completed usage and **$1.0676**
to the conservative ledger. The API ceiling remains $6, within the authorized $7.
User-started UI requests are outside this ledger; these totals are not an account bill.

The successful run was also copied, with its own checkpoint history only, into the ordinary local `artifacts/checkpoints.sqlite`. Existing runs were not overwritten. Restore the same Run ID in the ordinary app via **Saved runs**. Its approval remains pending. Browser restoration, populated SEO, approval controls, and mobile layout passed; screenshots are under the run's `browser/` subdirectory.

To inspect the separate QA checkpoint database without paying for another generation:

```bash
CHECKPOINT_PATH=artifacts/live-validation/checkpoints.sqlite \
python -m streamlit run app.py --server.port 8502
```

Open **Saved runs** and restore `24a9ad06-588c-476d-890e-f9f758bfc40c`.
Inspect the article, source evidence, and SEO before approving or rejecting it.

## Subsequent AWS region fix

The user supplied a screenshot identifying `aws.smith.langchain.com` as their account host.
The local `.env` now specifies `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com`.
The same key returned HTTP 200. A small connectivity trace was then uploaded and confirmed
by remote lookup; see `artifacts/live-validation/aws-tracing.json`. No extra OpenAI generation
was used for this check. Earlier full article runs were sent to the wrong region, so their
remote traces are not claimed as recovered. A brief bounded retry now handles read-index delay.
The latest offline suite is **114 passed, 1 live test deselected**; Ruff checks pass.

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

The general opt-in Pytest live test was not rerun here and is not claimed as passed.
Targeted paid QA outcomes are reported separately. Test backend fixtures are not
used as live article or screenshot evidence.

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
These were the totals before the subsequent 1000-word QA runs described below, not an account billing statement; other user-started app calls
are outside this QA ledger. The original runs encountered wrong-region HTTP 403; later full-run trace URLs
were confirmed after configuring the AWS endpoint.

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
credential probes were blocked by automatic approval review and were not executed. The user subsequently identified the AWS host, which was checked with the existing key and succeeded. Full article-run trace URLs have since been confirmed on the corrected endpoint; the sanitized full-span JSON export and its local visualization are now committed for teacher inspection without account access. A public sharing link or LangSmith-console screenshot has not been created. Region URLs are documented in [LangSmith Cloud regions](https://docs.langchain.com/langsmith/cloud-regions).
No new account, billing plan, key, workspace or public sharing link was created by QA.

A successful generated article does not establish factual truth: evidence is cited search
synthesis, not independently fetched full pages. Human review and the approval interrupt
remain required. Bounded revision exhaustion remains a legitimate unpublished outcome.

## Subsequent electric-versus-diesel UI run

User-started run `21e2e972-a204-4f16-8c86-bce244aa0db2` requested a 1000-word
comparison of electric and diesel cars. It stopped unverified after three corrections.
The last report has an excerpt not found verbatim in the article and a partially
supported inference joining life-cycle and production-impact evidence. No provider
error was recorded, and SEO was not reached. The supplied PDF also shows repeated
paragraph ideas and attribution of an EEA statement to an IEA-linked source; this
illustrates the limits of multi-source search synthesis and downstream attribution.
This run is not claimed as a successful validation. It was started through the UI,
outside the QA spend ledger. One verified marketing example does not establish a
success rate across topics or guarantee source accuracy.
