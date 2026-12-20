"""Streamlit dashboard for the real, checkpointed Content Studio pipeline."""

import json
from uuid import uuid4

import streamlit as st
from pydantic import ValidationError

from content_studio.config import Settings
from content_studio.export import render_markdown
from content_studio.graph import AGENTS
from content_studio.runtime import Studio
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState

st.set_page_config(page_title="AI Content Studio", page_icon="✦", layout="wide")
st.markdown(
    """<style>
.stApp {background:#f5f7fb;color:#14243b}
.block-container {max-width:1450px;padding-top:4rem}
h1,h2,h3 {color:#172e50;letter-spacing:-.025em}
[data-testid="stMetric"] {background:white;border:1px solid #e1e7f0;
 border-radius:12px;padding:14px}
[data-testid="stMetricValue"] {font-size:1.35rem}
[data-testid="stSidebar"] {background:#edf1f8}
.stButton>button[kind="primary"] {background:#2859b9;border-color:#2859b9}
[data-testid="stTabs"] {background:white;border-radius:12px;padding:16px}
</style>""",
    unsafe_allow_html=True,
)


def service(settings):
    if "studio" not in st.session_state:
        st.session_state.studio = Studio(settings)
    return st.session_state.studio


def pipeline_view(state=None, event=None):
    statuses = state.agent_status.copy() if state else {}
    if event:
        role = "fact_checker" if event["stage"] == "final_validation" else event["stage"]
        statuses[role] = event["status"]
    for column, agent in zip(st.columns(6), AGENTS, strict=True):
        column.metric(
            "SEO" if agent == "seo" else agent.replace("_", " ").title(),
            statuses.get(agent, "Waiting"),
        )
    if state:
        st.caption(
            f"Stage: {event['stage'] if event else state.current_stage} · "
            f"Revisions: {state.revision_count}/{state.max_revisions}"
        )
        if any("Revision required" in e for e in state.events):
            st.warning(
                "Revision loop: Fact-checker → Writer → Fact-checker. "
                "Every edited article is checked again before approval."
            )
        with st.expander("Execution timeline", expanded=bool(event)):
            st.code("\n".join(state.events) or "Starting research…", language=None)


def execute(settings, *, initial=None, decision=None):
    studio = service(settings)
    if initial:
        st.session_state.thread_id = initial.run_id
    thread = st.session_state.thread_id
    with st.status("Agents are working. Each stage appears below.", expanded=True) as progress:
        slot = st.empty()

        def update(state, event):
            with slot.container():
                pipeline_view(state, event)
            stage = event["stage"] if event else state.current_stage
            progress.update(label=f"Pipeline: {stage.replace('_', ' ').title()}")

        try:
            state, paused = studio.run(thread, initial=initial, decision=decision, callback=update)
            st.session_state.result = state
            st.session_state.paused = paused
            progress.update(
                label="Awaiting your approval" if paused else state.execution_status.title(),
                state="error" if state.errors else "complete",
                expanded=False,
            )
        except Exception as exc:
            st.error(
                f"Execution stopped ({type(exc).__name__}). Check your API configuration, "
                "connection, output directory, and checkpoint access. "
                "Restore this run using the Run ID below."
            )
        st.rerun()


st.caption("RESEARCH  /  WRITE  /  VERIFY  /  PUBLISH")
st.title("AI Content Studio")
st.write(
    "Turn a topic into a sourced article. Follow six agents, review their evidence, "
    "and decide what gets published."
)

try:
    settings = Settings()
except ValidationError:
    st.error("Invalid .env configuration. Check numeric limits and boolean values in .env.example.")
    st.stop()
problems = settings.problems()

with st.sidebar:
    st.subheader("Article brief")
    with st.form("brief"):
        topic = st.text_area(
            "Topic *",
            max_chars=1000,
            placeholder="How AI agents are transforming software development",
        )
        audience = st.text_input("Target audience", value="Software developers", max_chars=300)
        tone = st.selectbox(
            "Tone", ["Clear and professional", "Conversational", "Academic", "Practical"]
        )
        words = st.slider("Target words", 300, 3000, 1000, 100)
        revisions = st.number_input("Maximum revisions", 0, 8, settings.max_revisions)
        generate = st.form_submit_button("Generate Article", type="primary", width="stretch")
    st.caption(
        "Only the topic is required. Generation uses paid API calls. "
        "The revision budget covers factual corrections and human change requests."
    )
    st.divider()
    st.subheader("Restore a saved run")
    restore_id = st.text_input("Run ID", placeholder="Paste a previous run ID")
    restore = st.button("Restore checkpoint", disabled=bool(problems))
    if st.session_state.get("thread_id"):
        st.caption("Current Run ID")
        st.code(st.session_state.thread_id, language=None)
    st.caption("Local SQLite checkpoints preserve approval pauses across application restarts.")

if problems:
    st.info(
        "Configuration required\n\n"
        + "\n\n".join(problems)
        + "\n\nCopy .env.example to .env. OpenAI powers all agents and web search; "
        "LangSmith records the required execution traces."
    )

if generate:
    if not topic.strip():
        st.warning("Enter a topic to begin.")
    elif problems:
        st.error("Configure the missing API credentials before generating an article.")
    else:
        # Re-read configuration and create a fresh client when starting a new run.
        if "studio" in st.session_state:
            st.session_state.studio.close()
            del st.session_state.studio
        initial = PipelineState(
            topic=topic.strip(),
            target_audience=audience.strip() or "Software developers",
            tone=tone,
            target_word_count=words,
            max_revisions=int(revisions),
            run_id=str(uuid4()),
        )
        execute(settings, initial=initial)

if restore:
    try:
        from uuid import UUID

        restored_id = str(UUID(restore_id.strip()))
        state, paused = service(settings).snapshot(restored_id)
        if state:
            st.session_state.result, st.session_state.paused = state, paused
            st.session_state.thread_id = restored_id
            st.rerun()
        st.warning("No checkpoint found for that Run ID.")
    except ValueError:
        st.warning("Enter a valid Run ID.")

state = st.session_state.get("result")
paused = st.session_state.get("paused", False)
st.subheader("Pipeline")
pipeline_view(state)
if not state:
    st.divider()
    st.subheader("Your next article starts with a question")
    st.write(
        "Describe a focused topic in the sidebar. Research, outline, writing, "
        "fact-checking, editing, and SEO will appear here as the pipeline runs."
    )
    st.caption(
        "Nothing is published automatically. Your approval creates the final Markdown artifact."
    )
    st.stop()

status = "Verified · awaiting human approval" if paused else state.execution_status.title()
left, middle, right = st.columns(3)
left.metric("Article status", status)
middle.metric("Factual review", state.verification_status.title())
right.metric("Draft versions", len(state.draft_history))
for error in state.errors:
    st.error(error)
if state.trace_url:
    st.link_button("Open LangSmith trace", state.trace_url)
elif state.trace_id:
    st.caption(f"Trace ID: {state.trace_id}. A remote trace link has not been confirmed.")
if state.trace_warning:
    st.warning(state.trace_warning)
if state.execution_status == "unverified" and state.revision_count >= state.max_revisions:
    st.warning(
        "Revision limit reached. The article remains unpublished. "
        "Open Fact-checking to review unresolved claims and corrections."
    )

tabs = st.tabs(["Article", "Research", "Outline", "Fact-checking", "SEO", "Exports"])
with tabs[0]:
    st.markdown(render_markdown(state))
with tabs[1]:
    st.caption(
        "Evidence excerpts are cited web-search synthesis, not verbatim original-page quotations."
    )
    if state.research:
        for source in state.research.sources:
            with st.container(border=True):
                st.write(f"**{source.id} · {source.title}**")
                st.link_button("View source", str(source.url))
                st.write(source.evidence)
                st.caption(f"Publication date: {source.published_at or 'Not available'}")
with tabs[2]:
    if state.outline:
        st.subheader(state.outline.title)
        for section in state.outline.sections:
            with st.expander(f"{section.heading} · {section.target_words} words", expanded=True):
                for sub in section.subsections:
                    st.write(f"• {sub}")
                for claim in section.key_claims:
                    st.write(claim)
                st.caption("Supporting sources: " + ", ".join(section.source_ids))
with tabs[3]:
    st.write(f"**Verification: {state.verification_status.title()}**")
    for index, report in enumerate(state.fact_reports, start=1):
        with st.expander(
            f"Review {index} · {'Passed' if report.passed else 'Corrections required'}",
            expanded=index == len(state.fact_reports),
        ):
            st.dataframe(
                [
                    c.model_dump()
                    | {
                        "classification": c.classification
                        if c.is_factual
                        else "not a factual assertion"
                    }
                    for c in report.claims
                ],
                hide_index=True,
                width="stretch",
            )
            for note in [*report.review_notes, *report.validation_errors]:
                st.write(note)
    st.subheader("Review notes")
    st.write("\n\n".join(state.review_notes) or "No outstanding review notes.")
    st.subheader("Revision history")
    for version in state.draft_history:
        with st.expander(f"Version {version.version} · {version.stage}"):
            st.write("\n\n".join(version.feedback))
            st.markdown(version.article.markdown())
with tabs[4]:
    if state.seo:
        st.subheader(state.seo.title)
        st.write(state.seo.meta_description)
        st.code(state.seo.slug, language=None)
        st.write(f"**Primary keyword:** {state.seo.primary_keyword}")
        st.write("**Secondary keywords:** " + ", ".join(state.seo.secondary_keywords))
        st.write("**Tags:** " + ", ".join(state.seo.tags))
        for recommendation in state.seo.recommendations:
            st.write(recommendation)
    else:
        st.caption("SEO appears after the edited article passes factual validation.")
with tabs[5]:
    approved = state.execution_status == "published"
    st.download_button(
        "Download approved Markdown" if approved else "Download unpublished draft",
        state.final_markdown if approved else render_markdown(state),
        file_name="article.md" if approved else "unpublished.md",
        mime="text/markdown",
    )
    for label, name, data in [
        (
            "SEO metadata",
            "seo_metadata.json",
            state.seo.model_dump(mode="json") if state.seo else {},
        ),
        (
            "Research sources",
            "research_sources.json",
            state.research.model_dump(mode="json") if state.research else {},
        ),
        (
            "Fact-checking report",
            "fact_check_report.json",
            {
                "verification_status": state.verification_status,
                "reports": [
                    r.model_dump(mode="json") | {"passed": r.passed} for r in state.fact_reports
                ],
                "revision_count": state.revision_count,
            },
        ),
    ]:
        st.download_button(
            f"Download {label}", json.dumps(data, indent=2), file_name=name, mime="application/json"
        )

if paused:
    st.divider()
    st.subheader("Human approval")
    st.write(
        "The article passed the automated checks. Review the article, source evidence, "
        "and SEO metadata before publishing."
    )
    feedback = st.text_area(
        "Requested changes", max_chars=5000, placeholder="Describe what the writer should revise"
    )
    approve_col, change_col, reject_col = st.columns(3)
    if approve_col.button("Approve and publish", type="primary", width="stretch"):
        execute(settings, decision=ApprovalDecision(action="approve"))
    if change_col.button("Request changes", width="stretch"):
        if feedback.strip():
            execute(
                settings, decision=ApprovalDecision(action="changes", feedback=feedback.strip())
            )
        else:
            st.warning("Describe the requested changes first.")
    if reject_col.button("Reject article", width="stretch"):
        execute(settings, decision=ApprovalDecision(action="reject", feedback=feedback.strip()))
    if state.revision_count >= state.max_revisions:
        st.caption("Revision budget exhausted. Requesting changes will save an unpublished draft.")
