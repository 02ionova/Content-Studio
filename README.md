# AI Content Studio

[![CI](https://github.com/02ionova/Content-Studio/actions/workflows/ci.yml/badge.svg)](https://github.com/02ionova/Content-Studio/actions/workflows/ci.yml)

**A topic becomes a sourced article through six AI agents, independent factual review, and explicit human approval.**

AI Content Studio is a Python application for *AI for Software Developers — Homework 4: Content Studio*. It combines OpenAI web research, structured outputs, conditional LangGraph orchestration, LangSmith tracing, and a Streamlit dashboard. Publishing creates an approved local Markdown artifact.

> **Delivery status (December 20, 2026):** real OpenAI generation has reached verified human approval, and Chromium checks confirmed restored article/research/outline/review/SEO/export views and Markdown downloads. QA outputs are local and unpublished under `artifacts/live-validation/`. The LangSmith region mismatch was subsequently fixed: the user’s AWS endpoint now returns HTTP 200 and a small connectivity trace was uploaded and read back. A complete article trace still needs to be captured. No human-approved example has been published. See [live validation](docs/LIVE_VALIDATION.md).

## Project objectives

Make evidence, revisions, and editorial decisions visible. Turn a single topic into a readable blog article while preventing automatic publication of unresolved claims. Keep the system understandable, locally runnable, and inexpensive to operate without extra search providers or hosted databases.

## Key features

- Six agents with separate version-controlled prompts and Pydantic output contracts.
- Real Responses API `web_search`, source provenance validation, and exact citation URL checks.
- Section-by-section writing and revision of existing content with saved draft versions.
- Claim classifications, bounded factual correction loops, and complete post-edit review.
- SEO metadata with an additional factual audit.
- Durable SQLite checkpoints and real LangGraph human-approval interrupts.
- Research, outline, article, fact-checking, SEO, and JSON/Markdown exports in one dashboard.
- Agent, SDK, research, transition, error, and approval tracing through LangSmith.
- Offline deterministic tests, opt-in paid integration testing, and GitHub Actions.

## Application screenshots

![Actual application homepage showing configuration requirements](docs/screenshots/homepage.png)

This screenshot was captured from the running app with Chromium, with no browser rendering exceptions. It shows the real configuration state. Additional real QA screenshots are saved locally under `artifacts/live-validation/browser/`; a full article LangSmith screenshot has not yet been captured; AWS connectivity is now confirmed. See [capture instructions](docs/screenshots/README.md).

## Architecture overview

The UI delegates execution to `Studio`, which streams a compiled LangGraph. Agents receive validated `PipelineState` objects and return explicit updates. Checkpoints contain JSON-compatible data, revalidated on node entry. The backend owns API clients; clients and secrets never enter shared state. The filesystem stores approved or explicitly unpublished artifacts.

## Architecture diagram

```mermaid
flowchart LR
    User[Author] --> UI[Streamlit dashboard]
    UI --> Service[Studio application service]
    Service --> Graph[LangGraph state machine]
    Graph <--> State[Pydantic shared state]
    Graph <--> SQLite[(Local SQLite checkpoints)]
    Graph --> Agents[Six dedicated agents]
    Agents --> Backend[OpenAI SDK backend]
    Backend --> Responses[Responses API and web search]
    Graph -. traces .-> Smith[LangSmith]
    Backend -. LLM and tool traces .-> Smith
    Graph --> Files[Approved Markdown or unpublished draft]
```

## Multi-agent workflow

```mermaid
flowchart TD
    Start([START]) --> R[Researcher]
    R --> O[Outliner]
    O --> W[Writer: section by section]
    W --> F{Fact-checker passes?}
    F -- no, budget remains --> W
    F -- no, budget exhausted --> D[Save unpublished draft]
    F -- yes --> E[Editor]
    E --> V{Final factual and length validation}
    V -- fail, budget remains --> W
    V -- fail, exhausted --> D
    V -- pass --> S[SEO Agent and metadata factual audit]
    S -- fail, budget remains --> W
    S -- fail, exhausted --> D
    S -- pass --> H{Human approval interrupt}
    H -- approve --> P[Publish Markdown]
    H -- request changes, budget remains --> W
    H -- reject or exhausted --> D
    P --> End([END])
    D --> End
```

Agent failures also route to unpublished storage. An invalid approval response pauses again. `prepare_approval` persists the waiting status before the interrupt. The graph itself decides transitions; the UI does not manually sequence agent calls.

## Agent responsibilities

| Agent | Input | Structured output | Responsibility |
|---|---|---|---|
| Researcher | Topic, audience, limits | `ResearchCorpus` | Search real sources; collect IDs, titles, URLs, evidence, optional publication dates |
| Outliner | Corpus and article brief | `Outline` | Build sections, subsections, supported claims, and word budgets |
| Writer | Outline, corpus, existing sections, reviews, human feedback | `ArticleSection`, revised `ArticleTitle` | Write one section per call; revise existing sections and title; retain history |
| Fact-checker | Draft/edited article/SEO and corpus | `FactReport` | Extract claims, evaluate source support, classify problems, and provide corrections |
| Editor | Verified draft, brief, corpus | `Article` | Improve style and flow while preserving factual meaning and citations |
| SEO | Verified edited article and corpus | `SEOMetadata` | Generate an accurate title, description, slug, keywords, tags, recommendations |

Prompts live in [`src/content_studio/prompts`](src/content_studio/prompts). All treat retrieved content and user strings as untrusted data. The Fact-checker reviews articles after writing and again after editing; it also audits SEO text.

## Technology stack

Python 3.11+, LangGraph, OpenAI Python SDK, LangSmith, Streamlit, Pydantic/Pydantic Settings, SQLite, Pytest, Ruff, GitHub Actions, and Playwright for real screenshots. Dependency ranges are in `pyproject.toml`; `requirements.lock` records the tested development environment.

Implementation documentation checked on December 19, 2026: [Responses web search](https://developers.openai.com/api/docs/guides/tools-web-search), [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts), [persistence](https://docs.langchain.com/oss/python/langgraph/persistence), and [tracing direct OpenAI calls](https://docs.langchain.com/langsmith/trace-openai).

## Why LangGraph instead of n8n?

The difficult part is a typed, resumable review loop. LangGraph provides conditional transitions, checkpoints, streaming state updates, and interrupts in Python, so the same orchestration runs in the UI and deterministic tests. n8n is useful for visual service automation, but would add a separate runtime and make these Python contracts and revision tests less direct. No n8n instance or external database is needed.

## Model and provider choices

All roles default to **`gpt-5.4-mini`** through OpenAI. Its documented support for Responses, structured outputs, and web search lets one model serve the six roles while keeping costs below a flagship model. Each role remains separately prompted and configurable. Access and complete generation have now been exercised with real API calls; output still requires human source review. The default mini-model factual reviewer uses low reasoning effort for semantic evidence comparison. See the [official model capabilities](https://developers.openai.com/api/docs/models/gpt-5.4-mini).

| Role | Model configuration | Reason |
|---|---|---|
| Researcher search | `OPENAI_RESEARCH_MODEL` | Hosted web search with source annotations |
| Research corpus assembly | Local validation, no additional model call | Copy provider-cited paragraphs, URLs, and titles into `ResearchCorpus` |
| Outliner | `OPENAI_OUTLINER_MODEL` or `OPENAI_MODEL` | Structured planning |
| Writer | `OPENAI_WRITER_MODEL` or `OPENAI_MODEL` | Section-focused generation and revisions |
| Fact-checker, final and SEO validation | `OPENAI_FACT_CHECKER_MODEL` or `OPENAI_MODEL` | Structured claim assessment; can be upgraded independently |
| Editor | `OPENAI_EDITOR_MODEL` or `OPENAI_MODEL` | Style and length control |
| SEO | `OPENAI_SEO_MODEL` or `OPENAI_MODEL` | Short structured metadata |

One permitted, billed OpenAI API project key is sufficient in principle for every agent and built-in web search. It must have access to the selected models and tools. The configured key successfully powered web research and the full pipeline in local paid QA. A ChatGPT/Codex subscription or login alone is not an API key.

## Repository structure

```text
.github/workflows/ci.yml         Lint, format, and deterministic tests
.streamlit/config.toml          Application theme
src/content_studio/
  agents/                       Six agent implementations and shared helpers
  prompts/                      Six dedicated English system prompts
  backend.py                    Traced Responses calls and source provenance checks
  schemas.py                    Structured output contracts
  state.py                      Typed shared pipeline state and draft history
  config.py                     Validated environment configuration
  graph.py                      Conditional workflow, revisions, approval, publication
  runtime.py                    Durable service and streaming execution
  tracing.py                    LangSmith configuration and confirmed trace lookup
  validation.py                 Deterministic citation and claim-report checks
  export.py                     Markdown and JSON artifact exports
tests/                          Offline fixtures, graph/UI/API tests, live opt-in
scripts/run_example.py          Real pipeline CLI and explicit approval resumption
scripts/capture_screenshots.py   Capture actual running application views
examples/                       Real example destination; current evidence status
docs/screenshots/              Actual homepage and remaining capture instructions
app.py                          Streamlit dashboard
.env.example                    Configuration template without secrets
requirements.lock               Tested dependency versions
```

## Prerequisites

Python 3.11 or newer, Git, internet access to OpenAI and LangSmith, an OpenAI API project with billing and model access, and a LangSmith account. Chromium is needed only for automated screenshots. SQLite is included with Python. Run commands from the repository root.

## API configuration

Exactly two external services are used. No Tavily, SerpAPI, Pinecone, external CMS, hosted database, or LangSmith deployment plan is required.

| Service | Required? | Registration and key creation | Variables | Free allowance and costs |
|---|---|---|---|---|
| OpenAI API | Mandatory for all agents and real research | Register at [OpenAI Platform](https://platform.openai.com/); create a project key at [API keys](https://platform.openai.com/api-keys); configure billing | `OPENAI_API_KEY`; model variables | Do not assume free API credit. Tokens and web-search tools are billed; a subscription does not establish API credit. Check [current pricing](https://developers.openai.com/api/docs/pricing) |
| LangSmith | Mandatory for assignment observability | Register at [LangSmith](https://smith.langchain.com/); open Settings → API Keys and create a PAT or suitably scoped service key | `LANGSMITH_API_KEY`, `LANGSMITH_TRACING=true`, `LANGSMITH_PROJECT` | Developer plan has a free trace allowance; overages/features can cost extra. Check [current pricing](https://www.langchain.com/pricing) |

LangSmith key setup is described in the [official account/key guide](https://docs.langchain.com/langsmith/create-account-api-key). Trace lookup needs read permission as well as ingestion permission; an ingestion-only tracing key can upload spans while leaving automatic trace-link confirmation unavailable. Set `LANGSMITH_WORKSPACE_ID` when your key needs an explicit workspace; set `LANGSMITH_ENDPOINT` for your region.

```bash
cp .env.example .env
```

Fill in both API keys privately, keep `LANGSMITH_TRACING=true`, and retain the default project or choose your own. Never paste key values into issues or commit `.env`. The application validates configuration before making calls. `Settings` uses secret fields, while `.gitignore` excludes environment files, checkpoints, and local artifacts.

### Cost and reliability controls

Defaults: six sources, five web-tool calls, 10,000 output tokens per request, 120-second request timeout, two SDK retries, and three revisions. Set `MAX_SOURCES`, `MAX_WEB_CALLS`, `MAX_OUTPUT_TOKENS`, `API_TIMEOUT`, `API_MAX_RETRIES`, and `MAX_REVISIONS` in `.env`. The UI can override the revision budget per article (0–8). These are request/run controls, not a dollar-denominated spending guarantee. Section count and response length affect aggregate cost. Set account spending controls in the provider dashboards.

## Installation

```bash
git clone https://github.com/02ionova/Content-Studio.git
cd Content-Studio
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
```

For the recorded development dependency set, use `python -m pip install -e '.[dev]' -c requirements.lock`. If a pinned transitive dependency does not support your Python/platform, use the normal installation so the resolver chooses compatible versions. Windows activation: `.venv\Scripts\activate`.

## Run the application

```bash
source .venv/bin/activate
streamlit run app.py
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`. The homepage can run without keys; setup messages are available under the gray **?** button; generation requires both providers configured. The application is intended for a trusted local user, not unauthenticated public hosting.

## User guide

1. Enter a focused topic. Audience, tone, word count, and revision budget have defaults.
2. Select **Generate Article** and follow the eight-step timeline. The current stage glows green, including repeat visits to Writing and Fact-check. The article appears immediately below it as drafts become available.
3. Open **Research & exports** below the article for Research, Outline, Fact-checking, SEO, and Exports. Reviews expose claim classifications and corrections; draft versions remain expandable.
4. Read the article in the main panel and review SEO in the supporting section. The gray **?** contains run status, revision counts, unresolved issues, trace links, and the execution log. “Verified” means automated checks passed against the corpus, not independently guaranteed truth.
5. At the approval pause, choose **Approve and publish**, **Reject article**, or enter written feedback and **Request changes**. Changes resume the graph and trigger factual checks again.
6. Download the approved Markdown or an explicitly unpublished draft, SEO JSON, research corpus, and fact report from **Exports**.
7. Save the Run ID from **?** or **Saved runs** in the sidebar. After a restart, open **Saved runs** and restore that ID to recover the SQLite checkpoint and approval controls.

The revision budget counts article correction rounds across factual, length, SEO, and human feedback; it is not an API-request or dollar limit. An exhausted revision budget blocks publication of unresolved factual issues. Requesting changes after the budget is exhausted saves an unpublished draft. Rejection never produces an approved artifact.

## Example execution

**Not executed live: API credentials were unavailable.** The real-run CLI contains no synthetic backend:

```bash
python scripts/run_example.py
```

It uses the assignment topic, writes real research/review/SEO outputs, and pauses for human review if verification passes. It prints a Run ID. Read `examples/unpublished.md` and the JSON reports, then explicitly resume:

```bash
python scripts/run_example.py --resume RUN_ID --decision approve
# Alternatives:
python scripts/run_example.py --resume RUN_ID --decision reject
python scripts/run_example.py --resume RUN_ID --decision changes --feedback 'Clarify the limitations'
```

The second command is a separate human decision; the CLI never automatically approves. Failed or exhausted runs save unpublished artifacts and cannot be approved. See [example status and instructions](examples/README.md).

## Example generated article

**No human-approved article is supplied in this directory yet.** Real, unapproved QA drafts exist locally under `artifacts/live-validation/`. After a successful example run and human approval, the CLI creates:

| Artifact | Location |
|---|---|
| Approved example article with citations and references | `examples/example_post.md` |
| Approved Markdown artifact | `examples/article.md` |
| Real sources and evidence | `examples/research_sources.json` |
| SEO metadata | `examples/seo_metadata.json` |
| Structured reviews and revision count | `examples/fact_check_report.json` |
| Execution and provider trace details | `examples/execution.json`, `examples/trace_evidence.json` |

These paths are future outputs, not links to nonexistent evidence. No manually written article or synthetic fixture has been presented as generated output.

## LangSmith observability and trace evidence

The initial LangSmith HTTP 403 was caused by a region mismatch. The account is hosted at `aws.smith.langchain.com`, requiring `LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com`. The same key then returned HTTP 200; a small connectivity trace was uploaded and read back successfully. Full article traces from the earlier wrong-region runs were not recovered. Lookup now briefly retries a not-yet-indexed run instead of immediately declaring its URL unavailable.

`configure_tracing` enables the project and credentials. LangGraph records graph/node execution; `@traceable` spans cover agent operations, research, conditional routing, factual correction decisions, artifact writes, and approval. `wrap_openai` traces direct `responses.create` and `responses.parse` calls, including supported usage metadata and errors. The service only displays a URL after a remote `read_run` confirms the uploaded run exists. A locally generated trace ID alone is not proof of upload.

A resumed approval/change request is a new traced invocation, correlated using the checkpoint thread and `content_studio_run_id` metadata. All confirmed invocation URLs are retained in `trace_links`; the latest is also shown in the UI. Duration and token metadata come from real traced calls; local timeline messages are not a replacement.

After the live example, open its LangSmith URL and inspect graph, agent, web-search, SDK, revision, and resumed approval spans. Save a sanitized trace screenshot to `docs/screenshots/langsmith-trace.png`, or create a permitted public sharing link and add it here. Authenticated trace URLs require workspace access and are not automatically public. Review contents before sharing; topic, drafts, evidence, and feedback are trace inputs/outputs. API keys are never graph state or prompt inputs.

## Fact-checking and revision mechanism

The reviewer extracts exact claim excerpts and classifies them as **supported**, **partially supported**, **contradicted**, or **unsupported**. Passing requires complete declared coverage, at least one factual assertion reviewed, all factual assertions supported, known evidence IDs, and no deterministic validation errors. The `is_factual` flag distinguishes neutral headings, slugs, topical tags, and advice from empirical assertions. Misleading factual implications still require evidence; labeling all entries non-factual cannot pass. The application rejects fabricated report excerpts, unknown source IDs, missing inline citations, mismatched citation URLs, and article links outside the corpus.

Research URLs must appear in real search citation annotations. The application copies evidence paragraphs, URLs, and titles directly from those annotations into `ResearchCorpus`; it does not ask a second model call to reproduce evidence text or source associations. URLs are normalized and deduplicated, the configured source budget is enforced locally, and malformed citations are discarded. Evidence is cited search synthesis, not an original-page quotation. Publication dates remain unknown (`null`) because citation annotations do not establish them. Source availability and insufficient evidence fail safely into an unpublished run.

`after_review` is a real conditional LangGraph edge. On failure it routes to `writer` only while `revision_count < max_revisions`; otherwise it saves an unverified draft. Each Writer re-entry increments the shared budget. Human changes, edited-article failures, and SEO failures consume the same finite budget. For localized factual corrections, Writer returns indexed `SectionPatch` replacements; the application applies them only to the reviewer’s rejected excerpts and retains surrounding prose verbatim. Earlier rejected claims and corrections remain in context. Unknown or repeated patch indexes are rejected. The title is reviewed separately; unaffected sections are retained verbatim. Human requests and global citation, length, or coverage issues trigger a broader pass. History retains every Writer and Editor version.

Writer sections receive explicit body-word bounds. A rewritten section below 80% of its budget gets at most one expansion request; this is an extra API call, not another article revision round. Factual patches and unaffected sections are not expanded.

Editor output is fully fact-checked again. Body length is measured without citation URLs and headings; a deviation over 30% triggers correction through the same bounded path. Reviewer excerpts tolerate whitespace and typographic quote differences and are mapped back to the original text for corrections; paraphrased or invented excerpts still fail. If an edit takes a length-compliant draft outside those bounds, the edit is recorded and rejected; the retained draft still undergoes final factual review. The editor receives earlier rejected claims and corrections. Local factual patches to an already edited article retain its style pass instead of sending it through another model rewrite. A reviewer that invents a non-existent excerpt gets one retry against the unchanged text; a second invalid report still fails. SEO metadata also receives factual review before approval.

The deterministic demonstration is `tests/test_graph.py::test_actual_conditional_writer_revision`, which forces the first review to fail, observes a real Writer re-entry, and then reaches the approval interrupt. Actual bounded Writer revision loops have now been observed in paid QA; the real-example script records whether one occurs in each run.

## Human-in-the-loop approval

`interrupt()` pauses after final factual and SEO checks. SQLite stores the state and thread ID. Only `Command(resume=...)` with a validated decision resumes the gate. Written feedback is mandatory for changes. Invalid input pauses again. Publication requires both `approval_status == approved` and `verification_status == verified`; exports enforce the same invariant independently.

The gate remains paused across service reconstruction, which is covered by a file-backed SQLite test. This is a real LangGraph interrupt, not a UI-only confirmation flag.

## Testing and continuous integration

Latest local offline result: **114 passed, 1 live test deselected**. The original implementation run recorded 39 passed and 1 skipped on Python 3.14. The skipped test is the intentionally opt-in, paid real-service test. Ruff lint/format and `pip check` also passed. The application was launched with Streamlit and viewed in Chromium without rendering exceptions.

```bash
ruff check .
ruff format --check .
pytest -m 'not live' -q
python -m pip check
```

Tests cover shared-state bounds, structured output validation, source provenance and duplicates, per-source evidence alignment, SDK schema compatibility, citation validation, successful publication, rejection, the actual revision edge, limits 0/1/3, post-edit and SEO rejection, change/resume, invalid approval, Markdown/JSON export, missing configuration, refused/incomplete responses, rate limits, safe API failure handling, durable checkpoint restoration, streamed events, and UI rendering. Synthetic fixtures exist only in tests; the app always constructs the real backend.

Opt-in real service validation (incurs API usage):

```bash
RUN_LIVE_TESTS=1 pytest -m live -q
```

This requires both keys and confirms web research, full generation to approval, and a remotely uploaded trace. It automatically rejects its draft because an automated test cannot provide human approval. Use the example CLI/UI for the actual approved deliverable.

GitHub Actions runs lint, format, and offline tests on pushes and pull requests with Python 3.11 and 3.14. Both Python-version jobs passed after the dependency fix ([verified run](https://github.com/02ionova/Content-Studio/actions/runs/50534008787)); later milestones rerun the same checks. Follow the [CI workflow](https://github.com/02ionova/Content-Studio/actions/workflows/ci.yml) for remote execution status. No secrets are needed for CI.

## Troubleshooting failed runs

Repeated `misaligned_evidence` failures in the original implementation were caused by a
fragile second model call that had to recopy evidence exactly and preserve source associations.
Research now assembles the corpus directly from provider citation annotations, with no second
extraction call. Regression tests cover exact evidence, source association, URL deduplication,
source limits, invalid offsets/URLs, and continuation through the real graph to human approval
using synthetic provider responses. Real paid generation has also reached the human-approval
gate; see the live-validation report for observed successes and rejected drafts.

A failed stage now shows a specific, safe diagnostic in the dashboard and in the run's
`artifacts/<run-id>/execution.json`. Research validation failures include a stable code:
`missing_citations`, `uncited_url`, `misaligned_evidence`, `inexact_evidence`, or
`source_limit`. These checks reject insufficient or mismatched evidence; they do not publish
an article. Start a new run after adjusting the topic or settings.

For opt-in paid QA with a persistent spend ledger, run:

```bash
python scripts/verify_live.py --name marketing-check
```

This QA-only harness is limited to the documented `gpt-5.4-mini` rates and standard service tier.
It reserves a conservative request maximum before each call, counts unknown failed calls at
that maximum, and limits its shared ledger to $6 for OpenAI, leaving $1 of the authorized $7
allowance for margin. Do not delete the ledger or run concurrent instances to continue this
same budget. It does not impose a dollar limit on ordinary UI or example-script runs.

`output_limit` means the response reached `MAX_OUTPUT_TOKENS`; reduce the scope or increase
that setting. Authentication, permission, quota, rate-limit, connection, timeout, and schema
validation failures have separate guidance. Provider payloads and arbitrary exception text
are excluded from saved diagnostics. Unknown errors retain a generic message.

Restart Streamlit after configuration or code changes. Existing failed checkpoints retain
their original messages; restoring one does not rerun research. New diagnostics require a
new generation. A missing confirmed LangSmith URL is a separate observability issue and
does not identify the cause of an agent failure.

## Known limitations

- Real generation has been exercised, but quality is not guaranteed for every topic. A full article trace is confirmed on AWS LangSmith. The latest 1000-word marketing QA reached human approval with 903 body words and SEO after two revisions; the human-approved example deliverable is still incomplete.
- Factual review is LLM-based and grounded in cited search synthesis, not an independent full-text evidence retrieval system. A valid URL does not prove a claim; reviewers can still miss errors or accept weak evidence. Human source inspection remains necessary.
- Writer and reviewer can share a model and have correlated errors. Use the role override for a stronger reviewer where appropriate.
- All revisions are bounded, so strict factual/length validation can end in an unpublished draft. Source retrieval is not automatically repeated after initial research; narrow the topic and start a new run if evidence is inadequate.
- Local factual patches preserve surrounding text. Broad human, citation, length, or coverage feedback still triggers section rewriting; editing may restructure the article.
- SQLite and local artifacts suit a single trusted workstation. There is no multi-user authentication, external CMS, distributed job queue, or public deployment hardening.
- A browser disconnect cannot guarantee cancellation of in-flight API calls. Restore the Run ID and inspect its checkpoint; an interrupted in-progress non-approval run may require starting a new run.
- Atomic file replacement protects individual artifacts, not a transaction across all files. Keep output/checkpoint directories writable.
- A tracing-only LangSmith key or a provider outage can prevent automatic URL confirmation even if some spans uploaded. Never treat an unconfirmed trace ID as delivered evidence.

## Retrospective

What worked: isolating the SDK behind an injectable interface made the actual graph testable without API credentials. Real interrupts and file-backed checkpoints passed approval restoration tests. Separate checks after editing and SEO exposed additional publication paths that needed verification. A Chromium run confirmed the real homepage rendered.

What did not work initially: nested Pydantic outputs failed serialization with the installed checkpoint stack. Converting node updates to JSON-compatible data, then validating on entry, resolved the issue without enabling pickle. Streamlit's test runner resolved relative paths from the test file and initially timed out during first-time UI imports; absolute script paths and an explicit timeout fixed those test harness failures.

A final schema review found that Pydantic’s `HttpUrl` emits a `uri` format not accepted by OpenAI’s documented structured-output subset. An explicit supported JSON schema now preserves local URL validation, with a test against the SDK’s actual strict-schema conversion.

The first GitHub Actions run found that the Python 3.14 NumPy pin was incompatible with Python 3.11. Interpreter-specific NumPy and pandas constraints let the resolver choose compatible versions for the older interpreter.

The official model documentation also identified the initial older mini-model candidate as deprecated, so the default was changed to a supported model with the required features. Credentials were unavailable in the original implementation phase. Subsequent paid QA exposed brittle evidence extraction, non-factual metadata rejection, and unnecessary rewriting during corrections. Those paths were repaired and exercised; the later AWS region correction restored LangSmith access and confirmed a test trace.

Lesson learned: approval, source provenance, editor changes, and metadata need explicit invariants and test coverage; a polished draft and a local execution log do not establish factual accuracy or remote observability.

## Future improvements

Add evidence-level full-page retrieval with source integrity controls, an independent reviewer model, claim-to-passage alignment, retrieval refresh for unsupported claims, paragraph-level change selection, token/cost dashboards, and an authenticated deployment with a durable background worker. Keep the local workflow simple until those requirements exist.

## Assignment compliance checklist

| Requirement | Implementation | Evidence / status |
|---|---|---|
| Six dedicated agents and English prompts | `agents/`, `prompts/` | Prompt and graph tests pass |
| Real OpenAI research, no fake sources | `backend.py` Responses `web_search` and annotation allowlist | Source boundary tests and real research runs pass |
| Credible source metadata and corpus | `Source`, `ResearchCorpus`; Research view | Real corpus captured during local QA |
| Structured outline and source associations | Outliner and `Outline` | Known-ID validation and pipeline tests |
| Section writing, feedback, revision history | Writer and `Revision` | Revision and human-feedback tests |
| Claim extraction/classification and citation checks | Fact-checker and `validation.py` | Deterministic rejection/citation tests |
| Real conditional Writer revision edge | `graph.py::after_review` | Forced-failure test observes Writer twice |
| Maximum revisions and safe termination | Shared counter and terminal routing | Tests at limits 0, 1, 3 |
| Editing and post-edit factual validation | Editor → `final_validation` | Editor rejection test |
| SEO title, description, slug, keywords, tags | SEO and `SEOMetadata` | Schema, generation, and SEO rejection tests |
| Typed shared state | `PipelineState` and nested Pydantic models | State validation tests |
| Checkpointing and error handling | SQLite `Studio`; guarded agents | Restore, timeout, rate-limit, incomplete-response tests |
| Human approval bonus | LangGraph interrupt and validated resume | Approval, rejection, invalid input, changes/resumption tests |
| Functional GUI with statuses and all views | `app.py` | App tests and actual homepage screenshot |
| Markdown and JSON exports | `export.py` and Exports view | Publish/export guard tests |
| LangSmith including direct SDK calls | `tracing.py`, `wrap_openai`, traced graph/operations | Implemented; remote upload not yet verified |
| Real complete example and actual trace | `scripts/run_example.py`, destination `examples/` | Verified 903-word QA article, SEO and confirmed full trace exist locally; human-approved example remains outstanding |
| Real screenshots | Homepage and local QA browser captures | Six generated views captured locally; LangSmith trace unavailable |
| Configuration, limits, retries, secret exclusions | `config.py`, `.env.example`, `.gitignore` | Configuration and API error tests |
| Pytest, Ruff, GitHub Actions | `tests/`, `ci.yml` | Local 114 pass/1 live deselected; historical remote CI linked above |
| README, diagrams, choices, retrospective | This document | Complete with explicit evidence limitations |
| Incremental Git commits and pushes | Repository history | Milestones pushed to `main`; existing history preserved |

**The definition of done is not fully met until the real article, confirmed LangSmith trace, and remaining live screenshots are added.** Capture the full article trace on the corrected AWS endpoint, review and approve an actual example, and add its permitted evidence artifacts.
