"""ResumeLens: AI Resume Analyzer — Streamlit Entry Point.

This file handles only UI state, user inputs, caching, and rendering.
All parsing, prompting, and LLM logic live in `core/`.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from core.analyzer import AnalysisConfig, analyze_resume, compute_input_hash
from core.llm_client import (
    LLMRateLimitError,
    LLMServiceError,
    LLMTimeoutError,
    MissingAPIKeyError,
    OpenAILLMClient,
)
from core.parser import (
    MAX_JD_CHARS,
    EmptyDocumentError,
    ResumeParseError,
    ScannedPDFError,
    UnsupportedFileError,
    parse_pasted_text,
    parse_resume_bytes,
)
from core.prompts import PROMPT_VERSION
from core.report import to_json, to_markdown
from core.schemas import AnalysisResult
from ui.components import (
    load_css,
    render_action_plan,
    render_ats_keywords_tab,
    render_experience_gaps_tab,
    render_hero,
    render_improvements_tab,
    render_matched_skills_tab,
    render_missing_skills_tab,
    render_optional_stretch_sections,
    render_quick_stats,
    render_red_flags_and_limitations,
    render_score_header,
)

load_dotenv()

MIN_JD_CHARS = 200
SAMPLES_DIR = Path(__file__).parent / "samples"

st.set_page_config(
    page_title="ResumeLens — AI Resume Analyzer",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="collapsed",
)

load_css()


def _init_session_state() -> None:
    """Initialize session state keys cleanly."""
    defaults = {
        "resume_text_input": "",
        "jd_text_input": "",
        "job_title_input": "",
        "company_input": "",
        "analysis_result": None,
        "sample_loaded": False,
        "api_key_override": "",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


@st.cache_data(show_spinner=False, ttl=3600)
def _cached_analyze(
    input_hash: str,  # noqa: ARG001 - included in cache key
    resume_text: str,
    job_description: str,
    seniority: str,
    tone: str,
    target_role: str,
    company: str,
    include_recruiter_view: bool,
    include_tailored_summary: bool,
    api_key: str,
) -> dict:
    """Run analysis and return a dict for Streamlit cache serialization."""
    config = AnalysisConfig(
        seniority=seniority,
        tone=tone,
        target_role=target_role,
        company=company,
        include_recruiter_view=include_recruiter_view,
        include_tailored_summary=include_tailored_summary,
    )
    client = OpenAILLMClient(api_key=api_key or None)
    result = analyze_resume(
        resume_text=resume_text,
        job_description=job_description,
        config=config,
        llm_client=client,
    )
    return result.model_dump()


def _load_sample_data() -> None:
    """Load the bundled sample resume and job description into session state."""
    sample_resume = (SAMPLES_DIR / "sample_resume.txt").read_text(encoding="utf-8")
    sample_jd = (SAMPLES_DIR / "sample_jd.txt").read_text(encoding="utf-8")
    st.session_state["resume_text_input"] = sample_resume
    st.session_state["jd_text_input"] = sample_jd
    st.session_state["job_title_input"] = "Senior Backend Engineer"
    st.session_state["company_input"] = "NovaScale AI"
    st.session_state["sample_loaded"] = True
    st.session_state["analysis_result"] = None


def _analyze_another_job() -> None:
    """Keep the current resume, clear the job description and previous result."""
    st.session_state["jd_text_input"] = ""
    st.session_state["job_title_input"] = ""
    st.session_state["company_input"] = ""
    st.session_state["analysis_result"] = None


def main() -> None:
    _init_session_state()
    render_hero()

    # Optional sidebar for API key fallback (if .env is not configured)
    with st.sidebar:
        st.subheader("Settings")
        st.text_input(
            "OpenAI API Key (optional)",
            type="password",
            key="api_key_override",
            help="Overrides OPENAI_API_KEY from .env for this session only (never stored).",
        )
        st.caption(
            f"Model: `{os.getenv('OPENAI_MODEL', 'gpt-4o-mini')}` · "
            f"Prompt: `{PROMPT_VERSION}`"
        )

    # ------------------------------------------------------------------
    # SCREEN 1: INPUT (LANDING)
    # ------------------------------------------------------------------
    col_resume, col_jd = st.columns(2, gap="large")

    parsed_resume_text: str | None = None
    resume_warning: str | None = None
    resume_error: str | None = None

    with col_resume:
        st.markdown('<div class="rl-card-title">1. Your Resume</div>', unsafe_allow_html=True)
        tab_upload, tab_paste = st.tabs(["Upload file", "Or paste text"])

        uploaded_file = None
        with tab_upload:
            uploaded_file = st.file_uploader(
                "Upload PDF, DOCX, or TXT (max 5 MB)",
                type=["pdf", "docx", "txt"],
                label_visibility="collapsed",
            )
            if uploaded_file is not None:
                try:
                    parsed = parse_resume_bytes(uploaded_file.getvalue(), uploaded_file.name)
                    parsed_resume_text = parsed.text
                    resume_warning = parsed.warning
                    st.caption(f"✓ Loaded `{uploaded_file.name}` ({len(parsed.text):,} chars)")
                except (UnsupportedFileError, ScannedPDFError, EmptyDocumentError, ResumeParseError) as exc:
                    resume_error = str(exc)

        with tab_paste:
            pasted_resume = st.text_area(
                "Paste your resume text",
                key="resume_text_input",
                height=220,
                placeholder="Paste your resume content here...",
                label_visibility="collapsed",
            )
            if uploaded_file is None and pasted_resume.strip():
                try:
                    parsed = parse_pasted_text(pasted_resume, label="Resume")
                    parsed_resume_text = parsed.text
                    resume_warning = parsed.warning
                except ResumeParseError as exc:
                    resume_error = str(exc)

        if resume_error:
            st.error(resume_error)
        elif resume_warning:
            st.warning(resume_warning)
        elif not parsed_resume_text:
            st.caption("Upload a resume file or paste your resume text to begin.")

    parsed_jd_text: str | None = None
    jd_warning: str | None = None
    jd_error: str | None = None

    with col_jd:
        st.markdown('<div class="rl-card-title">2. Job Description</div>', unsafe_allow_html=True)
        jd_raw = st.text_area(
            "Paste the target job description",
            key="jd_text_input",
            height=210,
            placeholder="Paste the full job description here (minimum 200 characters)...",
            label_visibility="collapsed",
        )
        jd_len = len(jd_raw.strip())
        if jd_len == 0:
            st.caption(f"0 / {MIN_JD_CHARS} minimum characters")
        elif jd_len < MIN_JD_CHARS:
            st.warning(
                f"Job description is {jd_len} characters — please add at least "
                f"{MIN_JD_CHARS - jd_len} more characters for an accurate analysis."
            )
        else:
            st.caption(f"✓ {jd_len:,} characters")
            try:
                parsed_jd = parse_pasted_text(jd_raw, label="Job description", max_chars=MAX_JD_CHARS)
                parsed_jd_text = parsed_jd.text
                jd_warning = parsed_jd.warning
            except ResumeParseError as exc:
                jd_error = str(exc)

        if jd_error:
            st.error(jd_error)
        elif jd_warning:
            st.warning(jd_warning)

        meta_c1, meta_c2 = st.columns(2)
        with meta_c1:
            job_title = st.text_input("Job title (optional)", key="job_title_input", placeholder="e.g. Backend Engineer")
        with meta_c2:
            company = st.text_input("Company (optional)", key="company_input", placeholder="e.g. Acme Corp")

    # Optional analysis settings
    with st.expander("Analysis settings & optional views", expanded=False):
        s1, s2, s3, s4 = st.columns(4)
        seniority = s1.selectbox("Seniority level", ["Intern", "Junior", "Mid", "Senior"], index=2)
        tone = s2.selectbox("Suggestion tone", ["Detailed", "Concise"], index=0)
        include_recruiter_view = s3.checkbox("Include Recruiter View", value=False)
        include_tailored_summary = s4.checkbox("Generate Tailored Summary", value=False)

    # Validation state for primary CTA
    disabled_reasons: list[str] = []
    if not parsed_resume_text:
        disabled_reasons.append("add your resume")
    if not parsed_jd_text:
        disabled_reasons.append(f"paste a job description (min {MIN_JD_CHARS} chars)")

    is_ready = len(disabled_reasons) == 0

    cta_col, sample_col = st.columns([3, 1], gap="medium")
    with cta_col:
        analyze_clicked = st.button(
            "Analyze my resume →",
            type="primary",
            use_container_width=True,
            disabled=not is_ready,
        )
        if not is_ready:
            st.caption(f"To continue, please {' and '.join(disabled_reasons)}.")
    with sample_col:
        st.button(
            "Try with sample data",
            use_container_width=True,
            on_click=_load_sample_data,
        )

    # ------------------------------------------------------------------
    # SCREEN 2: LOADING STATE & EXECUTION
    # ------------------------------------------------------------------
    if analyze_clicked and parsed_resume_text and parsed_jd_text:
        config = AnalysisConfig(
            seniority=seniority,
            tone=tone,
            target_role=job_title,
            company=company,
            include_recruiter_view=include_recruiter_view,
            include_tailored_summary=include_tailored_summary,
        )
        input_hash = compute_input_hash(parsed_resume_text, parsed_jd_text, config)
        api_key = st.session_state.get("api_key_override", "").strip()

        try:
            with st.status("Analyzing your resume...", expanded=True) as status:
                st.write("✓ Reading resume")
                time.sleep(0.15)
                st.write("✓ Understanding job description")
                time.sleep(0.15)
                st.write("⏳ Matching skills & ATS keywords...")

                result_dict = _cached_analyze(
                    input_hash=input_hash,
                    resume_text=parsed_resume_text,
                    job_description=parsed_jd_text,
                    seniority=seniority,
                    tone=tone,
                    target_role=job_title,
                    company=company,
                    include_recruiter_view=include_recruiter_view,
                    include_tailored_summary=include_tailored_summary,
                    api_key=api_key,
                )

                st.write("✓ Writing grounded suggestions")
                status.update(label="Analysis complete!", state="complete", expanded=False)

            st.session_state["analysis_result"] = AnalysisResult.model_validate(result_dict)

        except MissingAPIKeyError as exc:
            st.error(f"🔑 {exc}")
        except LLMRateLimitError as exc:
            st.warning(f"⏳ {exc}")
        except LLMTimeoutError as exc:
            st.warning(f"⏱️ {exc}")
        except LLMServiceError as exc:
            st.error(f"⚠️ {exc}")

    # ------------------------------------------------------------------
    # SCREEN 3: RESULTS DASHBOARD
    # ------------------------------------------------------------------
    result: AnalysisResult | None = st.session_state.get("analysis_result")
    if result is not None:
        st.divider()
        render_score_header(result)
        render_quick_stats(result)
        st.write("")

        t1, t2, t3, t4, t5 = st.tabs(
            [
                f"✅ Matched Skills ({len(result.skills_matched)})",
                f"❌ Missing Skills ({len(result.skills_missing)})",
                f"📉 Experience Gaps ({len(result.experience_gaps)})",
                f"✍️ Improvements ({len(result.resume_improvements)})",
                "🔑 ATS Keywords",
            ]
        )

        with t1:
            render_matched_skills_tab(result)
        with t2:
            render_missing_skills_tab(result)
        with t3:
            render_experience_gaps_tab(result)
        with t4:
            render_improvements_tab(result)
        with t5:
            render_ats_keywords_tab(result)

        st.write("")
        render_action_plan(result)
        render_optional_stretch_sections(result)
        render_red_flags_and_limitations(result)

        # Footer actions
        st.write("")
        f1, f2, f3 = st.columns(3, gap="medium")
        with f1:
            st.download_button(
                "⬇️ Download Markdown",
                data=to_markdown(result),
                file_name="resumelens_report.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with f2:
            st.download_button(
                "⬇️ Download JSON",
                data=to_json(result),
                file_name="resumelens_report.json",
                mime="application/json",
                use_container_width=True,
            )
        with f3:
            st.button(
                "🔄 Analyze another job",
                use_container_width=True,
                on_click=_analyze_another_job,
            )

        st.caption(
            f"ResumeLens · Prompt `{PROMPT_VERSION}` · "
            "Privacy: your resume is processed in memory and never stored on disk."
        )


if __name__ == "__main__":
    main()
