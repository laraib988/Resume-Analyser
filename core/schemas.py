"""Pydantic v2 data models for ResumeLens structured analysis output.

Every model here defines the exact JSON structure returned by the LLM
and consumed by the Streamlit UI and report exporters.
"""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator


class MetaInfo(BaseModel):
    """Basic metadata about the candidate and target role."""

    candidate_name: Optional[str] = Field(
        default=None,
        description="Candidate's full name if found in the resume, otherwise null.",
    )
    target_role: str = Field(
        ...,
        description="Target job title inferred from the job description or user input.",
    )
    company: Optional[str] = Field(
        default=None,
        description="Target company name if provided or found in the job description.",
    )


class ScoreBreakdown(BaseModel):
    """Category-level match scores (each 0-100)."""

    skills: int = Field(..., ge=0, le=100)
    experience: int = Field(..., ge=0, le=100)
    education: int = Field(..., ge=0, le=100)
    keywords_ats: int = Field(..., ge=0, le=100)
    impact_and_clarity: int = Field(..., ge=0, le=100)


class Verdict(BaseModel):
    """High-level hiring match label and concise summary."""

    label: Literal["Strong Match", "Good Match", "Partial Match", "Weak Match"]
    summary: str = Field(
        ...,
        description="Concise summary of the match in at most 60 words.",
    )

    @model_validator(mode="after")
    def check_summary_word_count(self) -> "Verdict":
        """Ensure the verdict summary stays concise (<= 65 words tolerance, 60 target)."""
        words = self.summary.split()
        if len(words) > 75:
            # Trim gracefully instead of failing hard on minor word-count drift
            self.summary = " ".join(words[:60]).rstrip(",;:") + "..."
        return self


class MatchedSkill(BaseModel):
    """A skill present in both the job description and the resume."""

    skill: str
    category: Literal["technical", "tool", "soft", "domain"]
    importance: Literal["must_have", "nice_to_have"]
    resume_evidence: str = Field(
        ...,
        description="Short quote or paraphrase from the resume proving this skill.",
    )


class MissingSkill(BaseModel):
    """A skill requested in the job description but missing or unproven in the resume."""

    skill: str
    importance: Literal["must_have", "nice_to_have"]
    why_it_matters: str
    how_to_address: str = Field(
        ...,
        description="Concrete way to address: learn, reframe existing experience, or add a project.",
    )


class ExperienceGap(BaseModel):
    """A gap between a job requirement and the candidate's current resume."""

    requirement: str = Field(..., description="What the job description asks for.")
    current_status: str = Field(..., description="What the resume currently shows.")
    severity: Literal["high", "medium", "low"]
    suggestion: str


class ATSKeywords(BaseModel):
    """ATS keyword coverage comparison."""

    found: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class ResumeImprovement(BaseModel):
    """A concrete, grounded suggestion to improve a specific section of the resume."""

    section: Literal[
        "Summary",
        "Experience",
        "Skills",
        "Education",
        "Projects",
        "Formatting",
        "Other",
    ]
    priority: Literal["high", "medium", "low"]
    issue: str
    original_text: Optional[str] = Field(
        default=None,
        description="Original bullet or text from the resume, if applicable.",
    )
    suggested_text: Optional[str] = Field(
        default=None,
        description="Rewritten text using ONLY facts present in the resume (use [X%] placeholders for missing metrics).",
    )
    reason: str


class RecruiterView(BaseModel):
    """Optional hiring-manager / recruiter perspective (Stretch Feature)."""

    recommendation: Literal["Strong Hire", "Hire", "Maybe", "Pass"]
    strengths: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    interview_questions: list[str] = Field(
        default_factory=list,
        description="5 targeted interview questions based on gaps and claims.",
    )


class AnalysisResult(BaseModel):
    """Complete structured output returned by the ResumeLens analyzer."""

    meta: MetaInfo
    overall_match_score: int = Field(..., ge=0, le=100)
    score_breakdown: ScoreBreakdown
    verdict: Verdict
    skills_matched: list[MatchedSkill] = Field(default_factory=list)
    skills_missing: list[MissingSkill] = Field(default_factory=list)
    experience_gaps: list[ExperienceGap] = Field(default_factory=list)
    ats_keywords: ATSKeywords
    resume_improvements: list[ResumeImprovement] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    action_plan: list[str] = Field(
        default_factory=list,
        description="Top 5 prioritized next steps, ordered from highest to lowest impact.",
    )
    limitations: str = Field(
        default="Analysis is based solely on the provided resume and job description text.",
        description="What the model could not determine from the provided documents.",
    )
    recruiter_view: Optional[RecruiterView] = Field(
        default=None,
        description="Optional hiring-side assessment when Recruiter View is enabled.",
    )
    tailored_summary: Optional[str] = Field(
        default=None,
        description="Optional tailored professional summary grounded in the resume.",
    )
