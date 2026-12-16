"""Export helpers for converting an `AnalysisResult` to Markdown or JSON."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from core.prompts import PROMPT_VERSION
from core.schemas import AnalysisResult


def to_json(result: AnalysisResult) -> str:
    """Serialize `AnalysisResult` to pretty-printed JSON with metadata."""
    payload = result.model_dump()
    payload["_export_meta"] = {
        "prompt_version": PROMPT_VERSION,
        "exported_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def to_markdown(result: AnalysisResult) -> str:
    """Render `AnalysisResult` as a clean, shareable Markdown report."""
    lines: list[str] = []

    role = result.meta.target_role
    company = f" at {result.meta.company}" if result.meta.company else ""
    candidate = result.meta.candidate_name or "Candidate"

    lines.append(f"# ResumeLens Analysis Report — {role}{company}")
    lines.append(f"**Candidate:** {candidate}  ")
    lines.append(
        f"**Overall Match:** {result.overall_match_score}/100 ({result.verdict.label})"
    )
    lines.append("")
    lines.append(f"> {result.verdict.summary}")
    lines.append("")

    # Score Breakdown
    sb = result.score_breakdown
    lines.append("## Score Breakdown")
    lines.append("| Category | Score |")
    lines.append("| --- | --- |")
    lines.append(f"| Skills | {sb.skills}/100 |")
    lines.append(f"| Experience | {sb.experience}/100 |")
    lines.append(f"| Keywords & ATS | {sb.keywords_ats}/100 |")
    lines.append(f"| Education | {sb.education}/100 |")
    lines.append(f"| Impact & Clarity | {sb.impact_and_clarity}/100 |")
    lines.append("")

    # Action Plan
    if result.action_plan:
        lines.append("## Top Prioritized Action Plan")
        for idx, step in enumerate(result.action_plan, start=1):
            lines.append(f"{idx}. {step}")
        lines.append("")

    # Matched Skills
    lines.append(f"## Matched Skills ({len(result.skills_matched)})")
    if result.skills_matched:
        for item in result.skills_matched:
            star = " ★ Must-Have" if item.importance == "must_have" else ""
            lines.append(
                f"- **{item.skill}** ({item.category}{star}) — _{item.resume_evidence}_"
            )
    else:
        lines.append("- No direct skill matches identified.")
    lines.append("")

    # Missing Skills
    lines.append(f"## Missing Skills ({len(result.skills_missing)})")
    if result.skills_missing:
        for item in result.skills_missing:
            tag = "Must-Have" if item.importance == "must_have" else "Nice-to-Have"
            lines.append(f"- **{item.skill}** [{tag}]")
            lines.append(f"  - *Why it matters:* {item.why_it_matters}")
            lines.append(f"  - *How to address:* {item.how_to_address}")
    else:
        lines.append("- No missing skills flagged.")
    lines.append("")

    # Experience Gaps
    lines.append(f"## Experience Gaps ({len(result.experience_gaps)})")
    if result.experience_gaps:
        for gap in result.experience_gaps:
            lines.append(
                f"- **[{gap.severity.upper()}] {gap.requirement}**  \n"
                f"  Current status: {gap.current_status}  \n"
                f"  Suggestion: {gap.suggestion}"
            )
    else:
        lines.append("- No major experience gaps identified.")
    lines.append("")

    # ATS Keywords
    found_kw = ", ".join(result.ats_keywords.found) or "None"
    missing_kw = ", ".join(result.ats_keywords.missing) or "None"
    lines.append("## ATS Keywords")
    lines.append(f"- **Found:** {found_kw}")
    lines.append(f"- **Missing:** {missing_kw}")
    lines.append("")

    # Resume Improvements
    lines.append(f"## Resume Improvements ({len(result.resume_improvements)})")
    if result.resume_improvements:
        for imp in result.resume_improvements:
            lines.append(f"### [{imp.priority.upper()}] {imp.section}: {imp.issue}")
            if imp.original_text:
                lines.append(f"- **Original:** {imp.original_text}")
            if imp.suggested_text:
                lines.append(f"- **Suggested:** {imp.suggested_text}")
            lines.append(f"- **Why:** {imp.reason}")
            lines.append("")

    # Optional Tailored Summary
    if result.tailored_summary:
        lines.append("## Tailored Professional Summary")
        lines.append(result.tailored_summary)
        lines.append("")

    # Optional Recruiter View
    if result.recruiter_view:
        rv = result.recruiter_view
        lines.append("## Recruiter View")
        lines.append(f"**Recommendation:** {rv.recommendation}")
        if rv.strengths:
            lines.append("- **Strengths:** " + "; ".join(rv.strengths))
        if rv.risks:
            lines.append("- **Risks:** " + "; ".join(rv.risks))
        if rv.interview_questions:
            lines.append("**Suggested Interview Questions:**")
            for q in rv.interview_questions:
                lines.append(f"1. {q}")
        lines.append("")

    # Red Flags & Limitations
    if result.red_flags:
        lines.append("## Red Flags")
        for flag in result.red_flags:
            lines.append(f"- {flag}")
        lines.append("")

    lines.append("## Analysis Limitations")
    lines.append(result.limitations)
    lines.append("")
    lines.append("---")
    lines.append(
        f"*Generated by ResumeLens · Prompt version `{PROMPT_VERSION}` · "
        "Resumes are processed in memory and never stored.*"
    )

    return "\n".join(lines)
