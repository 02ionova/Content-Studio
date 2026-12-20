"""A quiet, live workspace for the checkpointed Content Studio pipeline."""

import json
from html import escape
from pathlib import Path
from uuid import UUID, uuid4

import streamlit as st
from pydantic import ValidationError

from content_studio.config import Settings
from content_studio.diagnostics import describe_failure
from content_studio.export import render_markdown
from content_studio.presentation import article_badge, preview_markdown, timeline_html
from content_studio.runtime import Studio
from content_studio.schemas import ApprovalDecision
from content_studio.state import PipelineState

st.set_page_config(page_title="AI Content Studio", page_icon="✦", layout="wide")
st.markdown(
    (Path(__file__).parent / ".streamlit" / "studio.css").read_text(), unsafe_allow_html=True
)


def service(settings):
    if "studio" not in st.session_state:
        st.session_state.studio = Studio(settings)
    return st.session_state.studio


def paint_workspace(timeline, article, state=None, event=None):
    timeline.markdown(timeline_html(state, event), unsafe_allow_html=True)
    with article.container():
        if state and (state.draft or state.edited_article):
            st.markdown(
                f'<div class="article-badge">{escape(article_badge(state))}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(preview_markdown(state))
        else:
            started = bool(state and state.execution_status == "running")
            heading = "Your article is taking shape" if started else "Start with a topic"
            detail = "Follow each step above." if started else "Add your brief in the sidebar."
            st.markdown(
                f'<div class="article-empty"><strong>{heading}</strong><p>{detail}</p></div>',
                unsafe_allow_html=True,
            )


def execute(settings, timeline, article, *, initial=None, decision=None):
    studio = service(settings)
    st.session_state.notice = None
    if initial:
        st.session_state.thread_id = initial.run_id
        st.session_state.result = initial
    st.session_state.paused = False
    thread = st.session_state.thread_id

    def update(state, event):
        st.session_state.result = state
        paint_workspace(timeline, article, state, event)

    paint_workspace(timeline, article, st.session_state.get("result"))
    try:
        state, paused = studio.run(thread, initial=initial, decision=decision, callback=update)
        st.session_state.result = state
        st.session_state.paused = paused
    except Exception as exc:
        st.session_state.notice = describe_failure("Pipeline", exc)
        state = st.session_state.get("result")
        if state:
            st.session_state.result = state.model_copy(
                update={
                    "execution_status": "failed",
                    "events": [*state.events, f"{state.current_stage}: Failed"],
                }
            )
    st.rerun()


try:
    settings = Settings()
    problems = settings.problems()
except ValidationError:
    settings = None
    problems = ["Invalid .env settings. Check the numeric and boolean values in .env.example."]

with st.sidebar:
    st.subheader("Article brief")
    with st.form("brief"):
        topic = st.text_area(
            "Topic *", max_chars=1000, placeholder="What would you like to explore?"
        )
        audience = st.text_input("Target audience", value="Software developers", max_chars=300)
        tone = st.selectbox(
            "Tone", ["Clear and professional", "Conversational", "Academic", "Practical"]
        )
        words = st.slider("Target words", 300, 3000, 1000, 100)
        with st.expander("Advanced settings"):
            revisions = st.number_input(
                "Maximum revisions",
                0,
                8,
                settings.max_revisions if settings else 3,
                help="Automatic correction rounds, shared across factual and length checks. "
                "This is not an API or spending limit.",
            )
        generate = st.form_submit_button("Generate Article", type="primary", width="stretch")
    with st.expander("Saved runs"):
        restore_id = st.text_input("Run ID", placeholder="Paste a previous run ID")
        restore = st.button("Restore checkpoint", disabled=bool(problems))
        if st.session_state.get("thread_id"):
            st.code(st.session_state.thread_id, language=None)

state = st.session_state.get("result")
paused = st.session_state.get("paused", False)
with st.container(key="workspace-header"):
    heading, help_column = st.columns([20, 1], vertical_alignment="center")
    heading.title("AI Content Studio")
    with (
        help_column,
        st.popover("?", help="Run details, notices, and help", key="run-help", width="content"),
    ):
        st.subheader("Run details")
        if notice := st.session_state.get("notice"):
            st.write(notice)
        for problem in problems:
            st.write(problem)
        if state:
            st.write(f"**Status:** {state.execution_status.replace('_', ' ').title()}")
            st.write(f"**Factual review:** {state.verification_status.title()}")
            st.write(f"**Automatic revisions:** {state.revision_count}/{state.max_revisions}")
            st.write(
                "This is a limit on article corrections, not API requests or dollars. "
                "Factual corrections, post-edit checks, length corrections, SEO corrections, "
                "and requested changes share this budget."
            )
            if (
                state.execution_status == "unverified"
                and state.revision_count >= state.max_revisions
            ):
                st.write(
                    "The correction budget was used up and some checks still need attention. "
                    "The article is saved as an unpublished draft. Read the notes below."
                )
            for note in dict.fromkeys([*state.errors, *state.review_notes]):
                if note:
                    st.write(note)
            if state.trace_warning:
                st.write(state.trace_warning)
            if state.trace_url:
                st.link_button("Open LangSmith trace", state.trace_url)
            st.caption("Run ID")
            st.code(state.run_id, language=None)
            with st.expander("Execution log"):
                st.code("\n".join(state.events) or "No steps completed yet.", language=None)
        else:
            st.write("Enter a topic to start research, writing, review, editing, and SEO.")
        st.caption(
            "Generation uses paid API calls. Nothing is published automatically. "
            "Only your approval creates the final published Markdown."
        )

# These two placeholders stay in place throughout streaming; no duplicate status panels.
timeline_slot = st.empty()
with st.container(key="article-preview"):
    article_slot = st.empty()

if generate:
    if not topic.strip():
        st.session_state.notice = "Enter a topic to begin."
        st.rerun()
    elif problems:
        st.session_state.notice = "Configure the API credentials and settings before generating."
        st.rerun()
    else:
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
        execute(settings, timeline_slot, article_slot, initial=initial)

if restore:
    try:
        restored_id = str(UUID(restore_id.strip()))
        restored, restored_pause = service(settings).snapshot(restored_id)
        if restored:
            st.session_state.result = restored
            st.session_state.paused = restored_pause
            st.session_state.thread_id = restored_id
            st.session_state.notice = None
        else:
            st.session_state.notice = "No checkpoint found for that Run ID."
    except ValueError:
        st.session_state.notice = "Enter a valid Run ID."
    st.rerun()

paint_workspace(timeline_slot, article_slot, state)
if not state:
    st.stop()

if paused:
    with st.container(key="approval-actions"):
        with st.expander("Requested changes"):
            feedback = st.text_area(
                "Requested changes",
                max_chars=5000,
                placeholder="Describe what the writer should revise",
            )
        approve_col, change_col, reject_col = st.columns(3)
        if approve_col.button("Approve and publish", type="primary", width="stretch"):
            execute(
                settings, timeline_slot, article_slot, decision=ApprovalDecision(action="approve")
            )
        if change_col.button("Request changes", width="stretch"):
            if feedback.strip():
                execute(
                    settings,
                    timeline_slot,
                    article_slot,
                    decision=ApprovalDecision(action="changes", feedback=feedback.strip()),
                )
            else:
                st.session_state.notice = "Describe the requested changes first."
                st.rerun()
        if reject_col.button("Reject article", width="stretch"):
            execute(
                settings,
                timeline_slot,
                article_slot,
                decision=ApprovalDecision(action="reject", feedback=feedback.strip()),
            )

with st.container(key="supporting-details"), st.expander("Research & exports"):
    tabs = st.tabs(["Research", "Outline", "Fact-checking", "SEO", "Exports"])
    with tabs[0]:
        st.caption("Evidence is cited web-search synthesis, not verbatim original-page quotations.")
        if state.research:
            for source in state.research.sources:
                with st.container(border=True):
                    st.write(f"**{source.id} · {source.title}**")
                    st.link_button("View source", str(source.url))
                    st.write(source.evidence)
                    st.caption(f"Publication date: {source.published_at or 'Not available'}")
    with tabs[1]:
        if state.outline:
            st.subheader(state.outline.title)
            for section in state.outline.sections:
                with st.expander(
                    f"{section.heading} · {section.target_words} words", expanded=True
                ):
                    for sub in section.subsections:
                        st.write(f"• {sub}")
                    for claim in section.key_claims:
                        st.write(claim)
                    st.caption("Supporting sources: " + ", ".join(section.source_ids))
    with tabs[2]:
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
    with tabs[3]:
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
    with tabs[4]:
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
                f"Download {label}",
                json.dumps(data, indent=2),
                file_name=name,
                mime="application/json",
            )
