# Real generated example

The committed [marketing example](marketing/) was produced by the real six-agent
OpenAI pipeline, not by a synthetic backend or a manually written replacement.

| Property | Recorded result |
|---|---|
| Topic | How AI agents could help in marketing |
| Audience | Entrepreneurs |
| Requested / actual body length | 1000 / 903 words |
| Sources | Five provider-cited sources |
| Corrections | Two article revision rounds |
| Final article and SEO review | Passed |
| Publication | Pending explicit human approval |
| Run ID | `24a9ad06-588c-476d-890e-f9f758bfc40c` |
| Trace ID | `b572da0e-12c9-4853-bf54-2b05018c6545` |

## Files

- [unpublished.md](marketing/unpublished.md): the actual produced Markdown post,
  retaining its **UNPUBLISHED — VERIFIED** banner, inline citations, and references.
- [research_sources.json](marketing/research_sources.json): sources and cited search
  synthesis; not independently fetched full pages.
- [seo_metadata.json](marketing/seo_metadata.json): generated title, description,
  slug, keywords, tags, and recommendations.
- [fact_check_report.json](marketing/fact_check_report.json): all six recorded reports,
  including failures before revision and passing final article/SEO reviews.
- [execution.json](marketing/execution.json): actual transitions and the approval pause.
- [trace_evidence.json](marketing/trace_evidence.json): authenticated remote trace URL
  and all 123 retrieved spans, with IDs, parents, names, times, status, and token counts.
  Inputs, outputs, headers, arbitrary metadata, and credentials were omitted.

The remote URL requires workspace access. The committed sanitized JSON and its
[visual rendering](../docs/screenshots/langsmith-trace-export.png) remain inspectable
without an account. The image is not the LangSmith web console. The approval interrupt
is expected control flow, not an API failure. No public sharing link was created.

These files supply the assignment's produced-post and run-trace deliverables. They do
not fabricate a human decision or claim that the post was published. New generation
is not needed to read them, and a fresh clone contains no private checkpoint database.

## Reproduce with real services

Configure `.env` privately, then run from the repository root:

```bash
python scripts/run_example.py --topic "How AI agents could help in marketing" --words 1000 --output artifacts/my-example
```

This incurs usage and generates a new Run ID; model outputs and source retrieval may
differ. Read the post, evidence, and reports. If verification reaches the approval gate,
resume only after making your own decision:

```bash
python scripts/run_example.py --resume RUN_ID --decision approve --output artifacts/my-example
# Or: --decision reject
# Or: --decision changes --feedback 'Describe the changes'
```

Approval creates approved Markdown and `example_post.md` in the selected output
folder. Exhausted/unverified runs cannot be approved. The local example's checkpoint
is available on the original workstation under its recorded Run ID, but is not shipped
with the repository. See [live validation](../docs/LIVE_VALIDATION.md) for other real
successes, failed probes, and the cost-accounting boundary.
