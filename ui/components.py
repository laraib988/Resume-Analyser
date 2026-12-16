"""Reusable Streamlit UI components for ResumeLens.

All HTML snippets escape untrusted text with `html.escape` so resume or
job-description content can never inject raw HTML into the page.
"""

from __future__ import annotations

import html
import json
from collections import defaultdict

import streamlit as st
import streamlit.components.v1 as components

from core.schemas import AnalysisResult


def _render_html(markup: str) -> None:
    """Render an HTML block in Streamlit without leading indentation (prevents Markdown code-block escaping)."""
    clean = "\n".join(line.lstrip() for line in markup.splitlines()).strip()
    st.markdown(clean, unsafe_allow_html=True)


def _compact_html(markup: str) -> str:
    """Strip leading indentation from HTML fragments so Markdown never treats them as code blocks."""
    return "\n".join(line.lstrip() for line in markup.splitlines()).strip()


def load_css(css_path: str = "ui/styles.css") -> None:
    """Inject the custom design system CSS into the Streamlit app."""
    with open(css_path, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def _score_color(score: int) -> str:
    """Return a semantic hex color based on the scoring rubric bands."""
    if score >= 85:
        return "#16A34A"  # Strong Match
    if score >= 70:
        return "#2563EB"  # Good Match (White & Blue theme)
    if score >= 50:
        return "#D97706"  # Partial Match
    return "#DC2626"      # Weak Match


def _verdict_badge_html(label: str) -> str:
    """Return an accessible badge with both an icon and text label."""
    mapping = {
        "Strong Match": ("rl-badge-success", "✓"),
        "Good Match": ("rl-badge-indigo", "●"),
        "Partial Match": ("rl-badge-warning", "▲"),
        "Weak Match": ("rl-badge-danger", "!"),
    }
    css_class, icon = mapping.get(label, ("rl-badge-indigo", "●"))
    return f'<span class="rl-badge {css_class}">{icon} {html.escape(label)}</span>'


def _priority_badge_html(priority: str) -> str:
    """Return a semantic priority/severity badge with icon + text."""
    p = priority.lower()
    if p == "high":
        return '<span class="rl-badge rl-badge-danger">● High</span>'
    if p == "medium":
        return '<span class="rl-badge rl-badge-warning">▲ Medium</span>'
    return '<span class="rl-badge rl-badge-success">○ Low</span>'


def _svg_donut_gauge(score: int) -> str:
    """Render a crisp circular SVG donut gauge for the overall match score."""
    radius = 54
    circumference = 2 * 3.14159265 * radius
    offset = circumference * (1 - max(0, min(100, score)) / 100)
    color = _score_color(score)

    return _compact_html(
        f"""
        <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;">
          <svg width="140" height="140" viewBox="0 0 140 140" role="img" aria-label="Overall match score {score} out of 100">
            <circle cx="70" cy="70" r="{radius}" fill="none" stroke="var(--rl-border)" stroke-width="12" />
            <circle
              cx="70" cy="70" r="{radius}" fill="none"
              stroke="{color}" stroke-width="12" stroke-linecap="round"
              stroke-dasharray="{circumference:.2f}"
              stroke-dashoffset="{offset:.2f}"
              transform="rotate(-90 70 70)"
            />
            <text x="70" y="68" text-anchor="middle" dominant-baseline="central"
                  font-size="30" font-weight="700" fill="var(--rl-text)">{score}</text>
            <text x="70" y="92" text-anchor="middle" dominant-baseline="central"
                  font-size="12" font-weight="500" fill="var(--rl-muted)">out of 100</text>
          </svg>
        </div>
        """
    )


def render_hero() -> None:
    """Render the clean landing header."""
    _render_html(
        """
        <div class="rl-hero">
          <h1>See your resume the way a recruiter does</h1>
          <p>Upload your resume + paste a job description. Get a match score, skill gaps, and rewrite suggestions.</p>
        </div>
        """
    )


def render_score_header(result: AnalysisResult) -> None:
    """Render the top score header card with donut gauge, verdict, and 5 breakdown bars."""
    role = html.escape(result.meta.target_role)
    company = f" · {html.escape(result.meta.company)}" if result.meta.company else ""
    candidate = html.escape(result.meta.candidate_name) if result.meta.candidate_name else "Your Resume"

    col_left, col_right = st.columns([1.15, 1.35], gap="large")

    with col_left:
        gauge_html = _svg_donut_gauge(result.overall_match_score)
        badge_html = _verdict_badge_html(result.verdict.label)
        summary_html = html.escape(result.verdict.summary)
        _render_html(
            f"""
            <div class="rl-card" style="height:100%;">
              <div style="font-size:0.82rem;color:var(--rl-muted);font-weight:600;margin-bottom:6px;">
                {candidate} → {role}{company}
              </div>
              <div style="display:flex;align-items:center;gap:20px;flex-wrap:wrap;">
                {gauge_html}
                <div style="flex:1;min-width:200px;">
                  <div style="margin-bottom:8px;">{badge_html}</div>
                  <p style="margin:0;font-size:0.95rem;color:var(--rl-text);">{summary_html}</p>
                </div>
              </div>
            </div>
            """
        )

    with col_right:
        sb = result.score_breakdown
        bars = [
            ("Skills Match (35%)", sb.skills),
            ("Experience Alignment (30%)", sb.experience),
            ("Keywords & ATS (15%)", sb.keywords_ats),
            ("Education (10%)", sb.education),
            ("Impact & Clarity (10%)", sb.impact_and_clarity),
        ]
        bars_html = ""
        for label, value in bars:
            color = _score_color(value)
            bars_html += _compact_html(
                f"""
                <div class="rl-bar-row">
                  <div class="rl-bar-header">
                    <span>{label}</span>
                    <span>{value}/100</span>
                  </div>
                  <div class="rl-bar-track">
                    <div class="rl-bar-fill" style="width:{value}%;background:{color};"></div>
                  </div>
                </div>
                """
            )
        _render_html(f'<div class="rl-card" style="height:100%;">{bars_html}</div>')


def render_quick_stats(result: AnalysisResult) -> None:
    """Render the 4 quick-stat metric tiles."""
    matched_count = len(result.skills_matched)
    missing_count = len(result.skills_missing)
    must_have_missing = sum(1 for s in result.skills_missing if s.importance == "must_have")
    gaps_count = len(result.experience_gaps)
    high_fixes = sum(1 for i in result.resume_improvements if i.priority == "high")

    c1, c2, c3, c4 = st.columns(4, gap="medium")
    tiles = [
        (c1, "Skills Matched", str(matched_count), "Verified in resume"),
        (c2, "Skills Missing", str(missing_count), f"{must_have_missing} must-have"),
        (c3, "Experience Gaps", str(gaps_count), "Requirements to address"),
        (c4, "High-Priority Fixes", str(high_fixes), "Biggest score impact"),
    ]
    for col, label, val, sub in tiles:
        with col:
            _render_html(
                f"""
                <div class="rl-metric-tile">
                  <div class="rl-metric-label">{label}</div>
                  <div class="rl-metric-value">{val}</div>
                  <div class="rl-muted" style="font-size:0.8rem;margin-top:2px;">{sub}</div>
                </div>
                """
            )


def render_matched_skills_tab(result: AnalysisResult) -> None:
    """Render matched skills grouped by category with expandable resume evidence."""
    if not result.skills_matched:
        st.info("No direct skill matches were detected. Check the Missing Skills tab to see what the job requires.")
        return

    grouped: dict[str, list] = defaultdict(list)
    for item in result.skills_matched:
        grouped[item.category].append(item)

    category_titles = {
        "technical": "Technical Skills",
        "tool": "Tools & Platforms",
        "domain": "Domain Knowledge",
        "soft": "Soft Skills",
    }

    for cat_key in ["technical", "tool", "domain", "soft"]:
        items = grouped.get(cat_key, [])
        if not items:
            continue
        st.markdown(f"**{category_titles.get(cat_key, cat_key.title())}**")
        chips = []
        for item in items:
            star = " ★" if item.importance == "must_have" else ""
            title_attr = html.escape(item.resume_evidence)
            chips.append(
                f'<span class="rl-chip rl-chip-green" title="{title_attr}">✓ {html.escape(item.skill)}{star}</span>'
            )
        st.markdown(f'<div class="rl-chip-wrap">{"".join(chips)}</div>', unsafe_allow_html=True)

    with st.expander("View resume evidence for matched skills"):
        for item in result.skills_matched:
            star = " (★ Must-Have)" if item.importance == "must_have" else ""
            st.markdown(f"- **{item.skill}**{star}: _{item.resume_evidence}_")


def render_missing_skills_tab(result: AnalysisResult) -> None:
    """Render missing skills sorted by must-have first with encouraging microcopy."""
    if not result.skills_missing:
        st.success("Great news — no missing skills were flagged for this role!")
        return

    must_haves = [s for s in result.skills_missing if s.importance == "must_have"]
    nice_to_haves = [s for s in result.skills_missing if s.importance != "must_have"]
    ordered = must_haves + nice_to_haves

    if must_haves:
        st.caption(
            f"You're missing {len(must_haves)} must-have skill(s). "
            "Check the 'How to address' tips below — some can often be reframed from existing projects."
        )

    for item in ordered:
        badge = (
            '<span class="rl-badge rl-badge-danger">★ Must-Have</span>'
            if item.importance == "must_have"
            else '<span class="rl-badge rl-badge-warning">○ Nice-to-Have</span>'
        )
        _render_html(
            f"""
            <div class="rl-card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                <span class="rl-card-title" style="margin:0;">{html.escape(item.skill)}</span>
                {badge}
              </div>
              <p style="margin:0 0 6px 0;"><strong>Why it matters:</strong> {html.escape(item.why_it_matters)}</p>
              <p style="margin:0;color:var(--rl-muted);"><strong>How to address:</strong> {html.escape(item.how_to_address)}</p>
            </div>
            """
        )


def render_experience_gaps_tab(result: AnalysisResult) -> None:
    """Render experience gaps with severity badges and actionable suggestions."""
    if not result.experience_gaps:
        st.success("Your experience aligns well with the job requirements — no major gaps found.")
        return

    for gap in result.experience_gaps:
        badge = _priority_badge_html(gap.severity)
        _render_html(
            f"""
            <div class="rl-card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                <span class="rl-card-title" style="margin:0;">{html.escape(gap.requirement)}</span>
                {badge}
              </div>
              <p style="margin:0 0 6px 0;"><strong>Current resume status:</strong> {html.escape(gap.current_status)}</p>
              <p style="margin:0;color:var(--rl-muted);"><strong>Suggestion:</strong> {html.escape(gap.suggestion)}</p>
            </div>
            """
        )


def _copy_button(text: str, key_suffix: str) -> None:
    """Render a lightweight client-side 'Copy improved bullet' button."""
    safe_json = json.dumps(text)
    btn_id = f"copy-btn-{key_suffix}"
    components.html(
        f"""
        <button id="{btn_id}" style="
          font-family: Inter, sans-serif;
          font-size: 13px;
          font-weight: 500;
          padding: 6px 12px;
          border-radius: 8px;
          border: 1px solid #CBD5E1;
          background: #FFFFFF;
          color: #0F172A;
          cursor: pointer;
        ">📋 Copy improved bullet</button>
        <script>
          const btn = document.getElementById("{btn_id}");
          btn.addEventListener("click", async () => {{
            try {{
              await navigator.clipboard.writeText({safe_json});
              btn.innerText = "✓ Copied!";
              setTimeout(() => btn.innerText = "📋 Copy improved bullet", 1800);
            }} catch (e) {{
              btn.innerText = "Copy failed";
            }}
          }});
        </script>
        """,
        height=40,
    )


def render_improvements_tab(result: AnalysisResult) -> None:
    """Render before/after resume improvements with section/priority filters and copy buttons."""
    if not result.resume_improvements:
        st.info("No specific bullet rewrites were suggested.")
        return

    sections = ["All"] + sorted({imp.section for imp in result.resume_improvements})
    priorities = ["All", "high", "medium", "low"]

    f1, f2 = st.columns(2)
    selected_section = f1.selectbox("Filter by section", sections, key="imp_filter_section")
    selected_priority = f2.selectbox("Filter by priority", priorities, key="imp_filter_priority")

    filtered = [
        imp
        for imp in result.resume_improvements
        if (selected_section == "All" or imp.section == selected_section)
        and (selected_priority == "All" or imp.priority == selected_priority)
    ]

    if not filtered:
        st.info("No improvements match the selected filters.")
        return

    for idx, imp in enumerate(filtered):
        badge = _priority_badge_html(imp.priority)
        before_html = ""
        if imp.original_text:
            before_html = _compact_html(
                f"""
                <div class="rl-before-box">
                  <span class="rl-box-label" style="color:var(--rl-danger);">Before (Original)</span>
                  {html.escape(imp.original_text)}
                </div>
                """
            )

        after_html = ""
        if imp.suggested_text:
            after_html = _compact_html(
                f"""
                <div class="rl-after-box">
                  <span class="rl-box-label" style="color:var(--rl-success);">After (Suggested Rewrite)</span>
                  {html.escape(imp.suggested_text)}
                </div>
                """
            )

        _render_html(
            f"""
            <div class="rl-card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
                <span class="rl-card-title" style="margin:0;">{html.escape(imp.section)} · {html.escape(imp.issue)}</span>
                {badge}
              </div>
              {before_html}
              {after_html}
              <p class="rl-muted" style="margin:6px 0 0 0;"><strong>Why this works:</strong> {html.escape(imp.reason)}</p>
            </div>
            """
        )
        if imp.suggested_text:
            _copy_button(imp.suggested_text, key_suffix=f"{idx}_{hash(imp.suggested_text) & 0xFFFF}")


def render_ats_keywords_tab(result: AnalysisResult) -> None:
    """Render found vs. missing ATS keywords and coverage percentage."""
    found = result.ats_keywords.found
    missing = result.ats_keywords.missing
    total = len(found) + len(missing)
    pct = int(round((len(found) / total) * 100)) if total > 0 else 0

    st.markdown(f"**ATS Keyword Coverage:** {pct}% ({len(found)} of {total} key terms found)")
    st.progress(pct / 100)

    col1, col2 = st.columns(2, gap="medium")
    with col1:
        st.markdown(f"**✓ Found ({len(found)})**")
        if found:
            chips = "".join(f'<span class="rl-chip rl-chip-green">✓ {html.escape(k)}</span>' for k in found)
            st.markdown(f'<div class="rl-chip-wrap">{chips}</div>', unsafe_allow_html=True)
        else:
            st.caption("No matching keywords detected.")

    with col2:
        st.markdown(f"**✕ Missing ({len(missing)})**")
        if missing:
            chips = "".join(f'<span class="rl-chip rl-chip-red">✕ {html.escape(k)}</span>' for k in missing)
            st.markdown(f'<div class="rl-chip-wrap">{chips}</div>', unsafe_allow_html=True)
        else:
            st.caption("All key terms are covered!")


def render_action_plan(result: AnalysisResult) -> None:
    """Render the top 5 prioritized action plan steps."""
    if not result.action_plan:
        return

    items_html = ""
    for idx, step in enumerate(result.action_plan[:5], start=1):
        items_html += _compact_html(
            f"""
            <div class="rl-action-item">
              <span class="rl-action-num">{idx}</span>
              <div style="font-size:0.95rem;color:var(--rl-text);">{html.escape(step)}</div>
            </div>
            """
        )

    _render_html(
        f"""
        <div class="rl-card">
          <div class="rl-card-title" style="margin-bottom:8px;">🎯 Top Prioritized Action Plan</div>
          {items_html}
        </div>
        """
    )


def render_optional_stretch_sections(result: AnalysisResult) -> None:
    """Render Recruiter View and Tailored Summary if enabled by the user."""
    if result.tailored_summary:
        _render_html(
            f"""
            <div class="rl-card">
              <div class="rl-card-title" style="margin-bottom:6px;">✨ Tailored Professional Summary</div>
              <p style="margin:0;">{html.escape(result.tailored_summary)}</p>
            </div>
            """
        )
        _copy_button(result.tailored_summary, key_suffix="tailored_summary")

    if result.recruiter_view:
        rv = result.recruiter_view
        _render_html(
            f"""
            <div class="rl-card">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                <span class="rl-card-title" style="margin:0;">🧑‍💼 Recruiter View</span>
                <span class="rl-badge rl-badge-indigo">Recommendation: {html.escape(rv.recommendation)}</span>
              </div>
            </div>
            """
        )
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Key Strengths**")
            for s in rv.strengths:
                st.markdown(f"- {s}")
        with c2:
            st.markdown("**Hiring Risks**")
            for r in rv.risks:
                st.markdown(f"- {r}")
        if rv.interview_questions:
            st.markdown("**Suggested Interview Questions**")
            for idx, q in enumerate(rv.interview_questions, start=1):
                st.markdown(f"{idx}. {q}")


def render_red_flags_and_limitations(result: AnalysisResult) -> None:
    """Render red flags and model limitations inside a collapsed expander."""
    with st.expander("Red flags & analysis limitations"):
        if result.red_flags:
            st.markdown("**Potential Red Flags**")
            for flag in result.red_flags:
                st.markdown(f"- {flag}")
        else:
            st.markdown("**Potential Red Flags:** None noted.")

        st.markdown(f"**Limitations:** {result.limitations}")
