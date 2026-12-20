# AI Content Studio

[![CI](https://github.com/02ionova/Content-Studio/actions/workflows/ci.yml/badge.svg)](https://github.com/02ionova/Content-Studio/actions/workflows/ci.yml)

**A single topic becomes a sourced blog post through six AI agents, factual correction loops, and a human approval gate.**

Built for **AI for Software Developers — Homework 4: Content Studio (multi-agent, final)**. Python, LangGraph, OpenAI Responses, LangSmith, and Streamlit power the complete workflow. “Publish” exports approved Markdown locally; it does not post to an external website.

## Current result

A real run of **“How AI agents could help in marketing”**, written for entrepreneurs, reached the approval gate with **903 body words**, **five sources**, **two revision rounds**, and complete SEO metadata. Its full LangSmith trace was read back from the remote service: **123 spans**, **27 LLM spans**, and **102.4 seconds**. The article remains **verified and unpublished**, awaiting a human decision.

The repository includes the [generated Markdown post](examples/marketing/unpublished.md), [SEO](examples/marketing/seo_metadata.json), [sources](examples/marketing/research_sources.json), [fact reports](examples/marketing/fact_check_report.json), [execution history](examples/marketing/execution.json), and [sanitized remote trace export](examples/marketing/trace_evidence.json). These are actual service outputs, not test fixtures.

**Validation:** 114 offline tests pass; Ruff lint/format and dependency checks pass. The paid opt-in Pytest test is separate and was not rerun as part of this documentation update. The CI badge above reports GitHub’s current result.

## Interface

The live timeline sits directly above the article. Its current step turns green; revised drafts revisit Writing and Fact-check. A gray **?** contains diagnostics and revision counts. Research, outline, reviews, SEO, and downloads are under **Research & exports**. Desktop and mobile layouts use the same live state.

![Current desktop interface with the real verified marketing article and active human-review stage](docs/screenshots/article.png)

![SEO generated and fact-checked for the same article](docs/screenshots/seo.png)

<details>
<summary>More actual screenshots: sources, outline, reviews, approval, exports, and mobile</summary>

### Research sources and evidence

![Research corpus with original source links](docs/screenshots/research.png)

### Structured outline

![Outline with section budgets and source associations](docs/screenshots/outline.png)

### Factual review and revision history

![Factual reviews and retained revisions](docs/screenshots/fact-checking.png)

### Human approval

![Approval, change request, and rejection controls for the real paused article](docs/screenshots/human-approval.png)

### Export

![Markdown and structured JSON downloads](docs/screenshots/exports.png)

### Mobile

<img src="docs/screenshots/article-mobile.png" width="390" alt="Actual mobile layout with the responsive timeline and article">

</details>

Screenshots were captured from the running Streamlit app by restoring the same real checkpoint. No generation or approval was triggered for the captures. See [capture details](docs/screenshots/README.md).

## Quick start

Requires Python 3.11+, Git, and billed OpenAI API access plus a LangSmith account. SQLite is included with Python. No additional search provider or hosted database is required.

```bash
git clone https://github.com/02ionova/Content-Studio.git
cd Content-Studio
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
cp .env.example .env
```

Fill in `.env` privately, then run:

```bash
python -m streamlit run app.py
```

Open `http://localhost:8501`. On Windows, activate with `.venv\Scripts\activate`. The homepage can be viewed without credentials; generation requires both services configured.

For an existing checkout, use `git pull --ff-only` and restart Streamlit. **Keep the existing `.env`; do not overwrite it with the template.** For the recorded dependency set, append `-c requirements.lock` to the installation command.

### Configuration

| Setting | Purpose |
|---|---|
| `OPENAI_API_KEY` | Billed project key for all six roles and built-in web search |
| `OPENAI_MODEL` | Default role model; the tested default is `gpt-5.4-mini` |
| `OPENAI_RESEARCH_MODEL` | Model used for research; defaults to `gpt-5.4-mini` |
| `LANGSMITH_API_KEY` | Trace ingestion and read access |
| `LANGSMITH_TRACING=true` | Enable assignment observability |
| `LANGSMITH_PROJECT` | Trace project, default `ai-content-studio` |
| `LANGSMITH_ENDPOINT` | API endpoint matching the account’s region |
| `LANGSMITH_WORKSPACE_ID` | Optional workspace scope when the key requires it |

Create keys using the [OpenAI API platform](https://platform.openai.com/api-keys) and [LangSmith account instructions](https://docs.langchain.com/langsmith/create-account-api-key). A ChatGPT subscription does not provide API billing credit. Check the providers’ [OpenAI pricing](https://developers.openai.com/api/docs/pricing) and [LangSmith pricing](https://www.langchain.com/pricing).

This workstation’s LangSmith account uses `https://aws.api.smith.langchain.com`. Other accounts must use their own [region endpoint](https://docs.langchain.com/langsmith/cloud-regions); do not copy the AWS setting blindly. An earlier wrong-region configuration produced HTTP 403 and was corrected.

`.env`, SQLite databases, and local `artifacts/` are ignored by Git. API keys are not stored in pipeline state, prompts, examples, or screenshots. See [.env.example](.env.example) for all settings.

### Limits and costs

Defaults are six sources, five web-tool calls, 10,000 output tokens per request, a 120-second request timeout, two SDK retries, and three article revision rounds. The UI can select 0–8 revisions. These are execution controls, **not an application-wide dollar limit**.

A severely short rewritten section gets at most one expansion request; a reviewer with an invented excerpt gets at most one retry on unchanged text. These additional API calls incur usage. The optional [paid QA harness](scripts/verify_live.py) has a separate persistent conservative spend ledger and a $6 API ceiling for the authorized $7 test allowance. It does not cover ordinary UI calls. Historical totals and failed runs are documented in [live validation](docs/LIVE_VALIDATION.md).

## Architecture

```mermaid
flowchart LR
    User[Author] --> UI[Streamlit dashboard]
    UI --> Studio[Studio service]
    Studio --> Graph[LangGraph state machine]
    Graph <--> State[Pydantic shared state]
    Graph <--> DB[(SQLite checkpoints)]
    Graph --> Agents[Six prompted agents]
    Agents --> Backend[OpenAI Responses backend]
    Backend --> Web[Hosted web search]
    Graph -. traces .-> Smith[LangSmith]
    Backend -. SDK traces .-> Smith
    Graph --> Files[Markdown and JSON artifacts]
```

The UI streams graph events; it does not manually sequence agent calls. `Studio` owns execution and restoration. Agents return explicit state updates; API clients stay outside shared state. Checkpoints contain JSON-compatible data, revalidated as Pydantic models on node entry.

**Why LangGraph rather than n8n?** The core problem is a typed, resumable review loop in Python. LangGraph supplies conditional edges, checkpointing, streaming, and real interrupts, and the same graph runs in the UI and tests. n8n would add another runtime without simplifying these Python contracts.

### Shared state

[`PipelineState`](src/content_studio/state.py) passes the brief, research corpus, outline, draft and edited article, factual reports, review notes, revision history/counter, SEO, approval and verification status, execution events/errors, final Markdown, and trace identifiers between agents. SQLite preserves a paused approval gate across service restarts.

### Six agents and model choices

| Agent | Main input → output | Model and reason |
|---|---|---|
| **Researcher** | Topic/audience → `ResearchCorpus` with source IDs, URLs, titles, evidence | `OPENAI_RESEARCH_MODEL`: hosted web search with source annotations |
| **Outliner** | Corpus/brief → structured `Outline` and section budgets | `OPENAI_OUTLINER_MODEL` or default: constrained planning |
| **Writer** | Outline/evidence/feedback → sections and indexed factual patches | `OPENAI_WRITER_MODEL` or default: section-level generation and targeted changes |
| **Fact-checker** | Article or SEO/evidence → `FactReport` | `OPENAI_FACT_CHECKER_MODEL` or default: structured claim assessment; low reasoning effort for the tested mini model |
| **Editor** | Verified draft/brief/earlier corrections → `Article` | `OPENAI_EDITOR_MODEL` or default: clarity and flow with length protection |
| **SEO agent** | Verified edited article → title, description, slug, keywords, tags | `OPENAI_SEO_MODEL` or default: short structured metadata |

All roles were tested with **OpenAI `gpt-5.4-mini`**. One provider supports hosted search and structured Responses outputs, while separate prompts and role overrides retain specialization. Source assembly after search is deterministic local code, with no second model call recopying evidence. [Model documentation](https://developers.openai.com/api/docs/models/gpt-5.4-mini).

All six [English prompts](src/content_studio/prompts) are version-controlled. Retrieved material and user-provided strings are treated as untrusted data. Separate roles do not guarantee independent errors when they share a model.

## Workflow and revision loop

```mermaid
flowchart TD
    Start([Topic]) --> R[Researcher]
    R --> O[Outliner]
    O --> W[Writer]
    W --> F{Fact-check passes?}
    F -- yes --> E[Editor]
    F -- no, budget remains --> W
    F -- no, exhausted --> D[Save unpublished]
    E --> V{Final factual and length check}
    V -- pass --> S[SEO and factual audit]
    V -- fail, budget remains --> W
    V -- fail, exhausted --> D
    S -- pass --> H{Human approval interrupt}
    S -- fail, budget remains --> W
    S -- fail, exhausted --> D
    H -- approve --> P[Export approved Markdown]
    H -- changes, budget remains --> W
    H -- reject or exhausted --> D
```

The actual [`after_review` conditional edge](src/content_studio/graph.py) sends failed reviews back to Writer while `revision_count < max_revisions`. The committed real example revisited Writer twice. The [execution events](examples/marketing/execution.json) and remote trace show the loop; a [forced-failure graph test](tests/test_graph.py) also verifies it deterministically.

Factual findings are supported, partially supported, contradicted, or unsupported. Passing requires complete declared coverage, at least one factual assertion, all factual assertions supported, known evidence IDs, and no validation errors. Neutral headings and recommendations are distinguished from empirical claims. Source IDs, URLs, and reviewer excerpts are checked locally; whitespace and typographic quote differences are tolerated without accepting changed wording or invented excerpts.

Local factual revisions replace only rejected spans and retain surrounding text. Broader length, citation, coverage, or human feedback can trigger section rewriting. Earlier corrections remain in context. Local patches to already edited prose do not trigger another editorial model rewrite; final factual validation still runs.

Body length excludes section headings and citation URLs. The accepted range is **±30%** of target. If an editor takes a compliant draft outside that range, the rejected edit stays in history and the original draft proceeds to final factual review. Unsupported facts and invalid citations still block publication. SEO is independently fact-checked before the approval gate.

## Real example and observability

| Evidence | Committed file |
|---|---|
| Produced Markdown post, with inline citations and references | [unpublished.md](examples/marketing/unpublished.md) |
| Five real sources and cited evidence | [research_sources.json](examples/marketing/research_sources.json) |
| SEO title, description, slug, tags, keywords | [seo_metadata.json](examples/marketing/seo_metadata.json) |
| Six recorded reviews, including failures and final passes | [fact_check_report.json](examples/marketing/fact_check_report.json) |
| Two correction rounds and approval pause | [execution.json](examples/marketing/execution.json) |
| Full remote trace’s sanitized 123-span export | [trace_evidence.json](examples/marketing/trace_evidence.json) |

**Run ID:** `24a9ad06-588c-476d-890e-f9f758bfc40c`

**Trace ID:** `b572da0e-12c9-4853-bf54-2b05018c6545`

[Open the confirmed LangSmith trace](https://aws.smith.langchain.com/o/74e1ba3c-8818-4800-8adb-7f8df3537f6c/projects/p/f38beeaf-cd68-46e1-ba00-9efe3b280b2a/r/b572da0e-12c9-4853-bf54-2b05018c6545?trace_id=b572da0e-12c9-4853-bf54-2b05018c6545&start_time=2026-12-20T12:07:49.258091). This authenticated link needs workspace permission. The committed export and image below are readable without an account; no public sharing permission was created.

![Graph-stage timeline rendered from the actual authenticated LangSmith trace export](docs/screenshots/langsmith-trace-export.png)

This image is a **local rendering of remote trace data**, not a screenshot of the LangSmith web console. The JSON includes every retrieved span’s parent ID, name, timestamps, status, duration, and token counts. Inputs, outputs, headers, arbitrary metadata, and credentials are omitted. Approval spans show the expected `GraphInterrupt`; the run is waiting for a human, not failing an API call.

LangGraph operations and direct SDK calls are traced through `@traceable` and `wrap_openai`. A trace URL is displayed only after remote lookup confirms the run exists. Approval/change resumption is a new traced invocation correlated by `content_studio_run_id`; confirmed URLs remain in `trace_links`.

The supplied article is an actual generated example and retains its **UNPUBLISHED — VERIFIED** banner. Including it for assessment does not approve publication. See [example provenance and reproduction](examples/README.md).

## Use the application

1. Enter a topic, audience, tone, and target word count; select **Generate Article**.
2. Follow the green active step and read drafts below the timeline.
3. Open **Research & exports** to inspect sources, outline, factual findings, SEO, and downloads.
4. Open **?** for diagnostics, the revision count, execution log, and confirmed trace links.
5. At the gate, choose **Approve and publish**, **Reject article**, or provide written feedback and **Request changes**.
6. Save the Run ID. **Saved runs → Restore checkpoint** restores a local SQLite run after restart.

A fresh clone includes the example documents and screenshots, but not the private SQLite checkpoint. On the original workstation, the example Run ID is also available in the ordinary local database. Restoring an exhausted run displays its result; it does not restart generation.

The bonus approval gate uses an actual LangGraph `interrupt()` and `Command(resume=...)`, not a UI-only flag. Publication requires both verified content and explicit approval, and the exporter enforces the same rule. Rejection never creates an approved post.

### Generate a new example from the CLI

```bash
python scripts/run_example.py --topic "How AI agents could help in marketing" --words 1000 --output artifacts/my-example
```

Read the generated Markdown and reports. Only after your own review, resume the printed Run ID with a separate decision:

```bash
python scripts/run_example.py --resume RUN_ID --decision approve --output artifacts/my-example
# Or: --decision reject
# Or: --decision changes --feedback 'Clarify the limitations'
```

These commands use real services and incur usage. No new generation is needed to read the committed example. The example script’s default topic is software development when `--topic` is omitted.

## Tests and CI

```bash
python -m pytest -m 'not live' -q
ruff check .
ruff format --check .
python -m pip check
```

**Local result: 114 passed, 1 paid test deselected.** Coverage includes real graph transitions, forced factual failures, revision limits, post-edit and SEO rejection, citation provenance, constrained patches, short-section repair, editor length protection, approval/rejection/changes, SQLite restoration, safe diagnostics, structured SDK boundaries, and Streamlit rendering. Test fixtures never provide production articles or screenshot data.

[GitHub Actions](.github/workflows/ci.yml) runs lint, format, and offline tests on Python **3.11 and 3.14** for pushes and pull requests. The current workflow status is linked by the badge. The opt-in `RUN_LIVE_TESTS=1 python -m pytest -m live -q` calls paid services and rejects its verified draft rather than approving it. Targeted real QA and its failed runs are documented separately in [LIVE_VALIDATION.md](docs/LIVE_VALIDATION.md).

## Repository map

```text
app.py                          Streamlit dashboard
.streamlit/                     Dark theme and responsive timeline styles
src/content_studio/
  agents/                       Six agents and shared revision helpers
  prompts/                      Six English system prompts
  backend.py                    Traced Responses calls and research evidence assembly
  state.py, schemas.py          Typed shared state and output contracts
  graph.py, runtime.py          Conditional workflow, SQLite, streaming, approval
  validation.py, export.py      Citation/report checks and guarded Markdown/JSON export
  config.py, tracing.py         Private configuration and confirmed trace lookup
examples/marketing/             Real post, sources, reviews, SEO, execution, trace export
scripts/                        Example CLI, paid QA, screenshot and trace rendering tools
docs/screenshots/               Current app screenshots and remote trace visualization
tests/                          Offline and opt-in real-service checks
.github/workflows/ci.yml         Python 3.11/3.14 checks
.env.example                    Configuration template; .env itself is never committed
```

## Retrospective

**What worked:** typed agent contracts and an injectable backend made conditional graph behavior testable. SQLite preserved real approval interrupts. Separate post-edit and SEO reviews caught publication paths that a single initial review would miss. Real browser checks confirmed checkpoint restoration, downloads, and responsive layouts.

**What failed and changed:** asking a second model call to recopy evidence caused brittle exact-match failures; research now copies provider-cited paragraphs directly. Early reviews rejected neutral metadata and invented excerpts; factual/non-factual distinctions and one bounded report retry reduced unnecessary rewrites. Authors undershot word budgets, editors shortened drafts, and repeated editing undid local corrections; measured section bounds, length protection, and retained edits address those cases. A wrong LangSmith region caused HTTP 403; the configured AWS endpoint now provides confirmed full traces. JSON-compatible checkpoint updates and a supported strict output schema resolved serialization/API contract failures.

The latest real 1000-word run reached approval after two corrections, while earlier probes still ended unpublished. Those failures are retained in the validation report. A later electric-versus-diesel UI run also exhausted its budget on an invalid excerpt and an unsupported inference; it is not counted as a successful test. Passing tests and one successful article do not guarantee source accuracy or success for every topic.

## Limitations and next steps

Evidence is cited web-search synthesis rather than independently fetched complete pages. LLM reviewers may miss errors, and shared models can have correlated mistakes. Human source inspection remains necessary. The app is for a trusted local user: SQLite and file exports are not a public multi-user publishing service. Provider outages, narrow evidence, or exhausted correction budgets can end with an unpublished draft. No CMS integration or automatic public posting is included.

Future work: independent full-page retrieval, stronger claim-to-passage alignment, retrieval refresh, a separately configured reviewer model, visible cost tracking, and authenticated background execution for shared hosting.

## Assignment checklist

| Requirement from Homework 4 | Implementation and evidence |
|---|---|
| Researcher, Outliner, Writer, Fact-checker, Editor, SEO | Six [agents](src/content_studio/agents) and dedicated [prompts](src/content_studio/prompts) |
| LangGraph or n8n, with justification | [LangGraph workflow](src/content_studio/graph.py); architecture and rationale above |
| Shared corpus, outline, draft, notes, final post | [Typed state](src/content_studio/state.py), SQLite, and JSON exports |
| Full-pipeline LangSmith/Langfuse observability | Confirmed [remote trace](examples/marketing/trace_evidence.json), 123-span export and screenshot above |
| Fact-checker can return work to Writer | Real conditional edge, two observed corrections in [execution.json](examples/marketing/execution.json), regression tests |
| Markdown blog post with inline source citations | Actual [generated post](examples/marketing/unpublished.md) and its five-source research corpus |
| Human approval before publishing — bonus | Durable interrupt, approve/reject/changes, verified-and-approved export guard |
| Git repository with pipeline and prompts | Source, prompts, tests, and incremental commit history |
| One produced example post and its run trace | Committed [marketing example](examples/marketing) and matching trace IDs |
| README diagram, role/model choices, retrospective | Included above, with actual interface screenshots and reproduction commands |

The mandatory generated-example and trace materials are supplied. Publication remains deliberately pending at the implemented human approval gate; no human decision has been fabricated.
