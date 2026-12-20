# Delivery report

## Delivery status

**Update December 20, 2026:** subsequent credential-authorized QA generated real verified articles, exercised Chromium views/downloads, and exposed LangSmith HTTP 403. See [current live validation](LIVE_VALIDATION.md). The remaining sections record the original delivery state and should not be read as a claim that credentials are still absent.

The application implementation is delivered and pushed to [02ionova/Content-Studio](https://github.com/02ionova/Content-Studio), branch **`main`**. Local checkout: `Content-Studio/` inside the supplied workspace. Existing workspace files were preserved, and the repository's original history was retained.

**The assignment is not fully complete:** the actual OpenAI-generated example article, confirmed remote LangSmith trace, and screenshots of generated content remain blocked by missing provider credentials. No article, research output, API success, live revision, or remote trace was fabricated.

## Implemented functionality

Six individually prompted AI agents use real OpenAI Responses integrations. LangGraph orchestrates research, outlining, section writing, factual review, conditional bounded revision, editing, complete post-edit review, SEO generation and factual validation, a durable human-approval interrupt, and approved/unpublished export.

Shared Pydantic state contains the brief, corpus/source metadata, outline, current and edited drafts, revision history, structured fact reports, notes, SEO, counters, approval/verification/execution status, errors, Markdown, and trace identifiers/confirmed URLs. SQLite checkpoints survive service reconstruction. Localized factual revisions retain unaffected sections; broader feedback is applied to the existing draft.

The Streamlit dashboard displays stage statuses, revision events, evidence links, outlines, claims and reviews, draft history, article previews, SEO metadata, approval/change/rejection controls, checkpoint restoration, and Markdown/JSON downloads. LangSmith instrumentation covers graph operations and direct OpenAI calls.

## Development milestones

All milestones were committed incrementally and pushed without rewriting history.

| Commit | Milestone |
|---|---|
| `f2b5f9d` | Package structure, dependencies, configuration template, secret exclusions |
| `192394c` | Validated shared state, evidence/agent contracts, first tests |
| `134985a` | Grounded OpenAI web research, six agents, dedicated prompts, graph/export integration |
| `28587a5` | Validated revision/approval paths and durable checkpoint service |
| `8335981` | Streamlit dashboard and saved-run restoration |
| `06c7a5a` | API boundary tests, real-run/screenshot scripts, and GitHub Actions |
| `a5dbf9c` | Python 3.11 dependency compatibility and approval/trace persistence fixes |
| `9fe20bc` | Source-specific evidence provenance and approval UI interaction tests |
| `3c260c8` | Responses schema compatibility and retained trace links across resumption |
| `4c53da6` | Targeted factual revisions preserving unaffected sections |

Documentation and the actual homepage screenshot are committed separately. See `git log --oneline` for the final complete history.

## Compliance summary

| Requirement | Status |
|---|---|
| Six real agents, dedicated English prompts, typed state | Implemented and deterministically tested |
| Real web research integration and citation provenance | Implemented; live validation blocked |
| Actual LangGraph conditional revision loop and finite limits | Tested, including limits 0/1/3 and forced first-review rejection |
| Editor and SEO factual revalidation | Tested |
| Human approval/rejection/changes and durable resumption | Implemented bonus; tested through graph and UI |
| Functional GUI and Markdown/JSON exports | Tested; actual homepage captured |
| LangSmith tracing including direct SDK calls | Integrated; no confirmed remote trace available |
| Pytest, Ruff, GitHub Actions | Local checks pass; Python 3.11/3.14 CI compatibility verified |
| Real example article and trace evidence | **Incomplete: credentials missing** |
| All requested screenshots | Homepage supplied; generated views/trace remain incomplete |
| English documentation, diagrams, setup, retrospective | Supplied in root README |
| Incremental Git commits and pushes, secret exclusions | Completed |

The [README compliance matrix](../README.md#assignment-compliance-checklist) maps individual requirements to implementation and evidence.

## Required and optional services

Only two API services are required. No optional third-party API services were introduced.

1. **OpenAI API — mandatory.** Powers every agent and built-in web search. Register at [OpenAI Platform](https://platform.openai.com/), enable project billing, and create a key at [API keys](https://platform.openai.com/api-keys). Set `OPENAI_API_KEY`. One appropriately permitted billed key is sufficient in principle for the six agents and web search; no separate search-provider key is required. Actual account/model/tool access could not be verified because the environment had no application API key. Existing Codex authentication does not establish access to a billed project API key. Do not assume free API usage; tokens and search calls can incur charges. See [pricing](https://developers.openai.com/api/docs/pricing).
2. **LangSmith — mandatory observability credential.** Register at [LangSmith](https://smith.langchain.com/) and create a PAT or suitably scoped service key under **Settings → API Keys**. Set `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, and `LANGSMITH_PROJECT=ai-content-studio`. Read permission is needed for automatic confirmation of uploaded trace URLs. The Developer plan has a free trace allowance, with potential paid overages/features; see [pricing](https://www.langchain.com/pricing). A paid deployment plan is unnecessary. See [key instructions](https://docs.langchain.com/langsmith/create-account-api-key).

Model names can be overridden globally and per role in `.env`. The documented default is `gpt-5.4-mini`, which supports structured Responses outputs and web search. Check its availability in your project. Browser screenshots use local Playwright/Chromium and require no API key.

## Configuration and launch

From the existing local checkout:

```bash
cd /Users/natalia/Desktop/PythonProject1/Content-Studio
source .venv/bin/activate
cp .env.example .env
```

Privately fill in `OPENAI_API_KEY` and `LANGSMITH_API_KEY` in `.env`. Keep tracing enabled. Set the workspace/region fields only when your LangSmith account requires them. Never commit `.env`.

On a fresh checkout:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
# Fill in both keys privately, then:
streamlit run app.py
```

The tested dependency set is available via `-c requirements.lock`; NumPy/pandas constraints account for interpreter compatibility. SQLite and artifact directories must be writable. Defaults and cost controls are documented in the README and `.env.example`.

## Validation results

- **39 tests passed, 1 live test skipped**, Python 3.14 locally.
- Ruff lint and formatting checks passed.
- `pip check` reported no broken requirements.
- Real Streamlit server launched successfully; Chromium rendered it without page exceptions.
- Actual screenshot: `docs/screenshots/homepage.png`.
- Both Python 3.11 and 3.14 CI jobs passed after correcting the initial NumPy pin incompatibility: [verified CI run](https://github.com/02ionova/Content-Studio/actions/runs/50534008787). Subsequent milestones run the same workflow; see the [latest runs](https://github.com/02ionova/Content-Studio/actions/workflows/ci.yml).
- The real-example command was attempted and exited with actionable missing-key messages before making API calls.
- The paid live API test, remote trace upload, generated output quality, and actual account/model/web-search access were not verified.

```bash
ruff check .
ruff format --check .
pytest -q
python -m pip check
# Opt in only after configuring both providers; incurs usage:
RUN_LIVE_TESTS=1 pytest -m live -q
```

The deterministic suite injects synthetic backends only in tests and executes the real LangGraph. Those fixtures are not example article or trace evidence. The opt-in live test generates to the approval gate and then rejects its draft; it cannot provide human approval.

## Example and trace locations

**No actual example article or remote trace exists yet.** The status is documented in `examples/README.md`.

After configuring both keys:

```bash
python scripts/run_example.py
```

Inspect `examples/unpublished.md`, `research_sources.json`, `seo_metadata.json`, and `fact_check_report.json` from the real run. If it reaches the approval pause, resume with your explicit decision:

```bash
python scripts/run_example.py --resume RUN_ID --decision approve
```

Approval creates `examples/example_post.md` and `examples/article.md`. The JSON reports remain alongside them. `examples/trace_evidence.json` records confirmed authenticated trace URLs and whether an actual live revision occurred. No live revision has been observed during this delivery. Share a sanitized real trace screenshot or an appropriately public LangSmith link in the README after reviewing its contents.

For actual additional screenshots:

```bash
python -m playwright install chromium
python scripts/capture_screenshots.py --run-id RUN_ID
```

See `docs/screenshots/README.md` for the remaining running-pipeline, revision, approval, and LangSmith captures.

## Known limitations and remaining manual actions

The factual reviewer is an LLM grounded in cited search synthesis, not an independent full-page verification engine. Correct citation provenance does not guarantee factual truth. Human review remains necessary. The default writer and reviewer share a configurable model. SQLite/local artifacts are intended for a trusted local user rather than a public multi-user service. Revision limits can correctly terminate with an unpublished article.

Remaining actions:

1. Configure the two provider keys and confirm billing/model/tool permissions.
2. Run the paid integration test and actual example, inspect sources and review findings, and explicitly approve only if appropriate.
3. Add the actual approved example, remote trace evidence, and remaining application screenshots.
4. Commit and push that real evidence, then update the README's incomplete-status statements based on observed results.

All credential-independent implementation, documentation, tests, local browser verification, and incremental Git delivery have been completed. The missing live evidence prevents a claim of full assignment completion.
