"""Analysis orchestration for ResumeLens.

Connects the cleaned resume/JD inputs, versioned prompts, and `LLMClient`
to produce a validated `AnalysisResult`.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from core.llm_client import LLMClient, OpenAILLMClient
from core.prompts import PROMPT_VERSION, SYSTEM_PROMPT, USER_PROMPT_TEMPLATE
from core.schemas import AnalysisResult


@dataclass(frozen=True)
class AnalysisConfig:
    """User-configurable options for the resume analysis."""

    seniority: str = "Mid"
    tone: str = "Detailed"
    target_role: str = ""
    company: str = ""
    include_recruiter_view: bool = False
    include_tailored_summary: bool = False


def compute_input_hash(resume_text: str, job_description: str, config: AnalysisConfig) -> str:
    """Return a stable SHA-256 hash for caching identical analysis requests."""
    payload = "|".join(
        [
            PROMPT_VERSION,
            resume_text,
            job_description,
            config.seniority,
            config.tone,
            config.target_role.strip(),
            config.company.strip(),
            str(config.include_recruiter_view),
            str(config.include_tailored_summary),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def analyze_resume(
    resume_text: str,
    job_description: str,
    config: AnalysisConfig | None = None,
    llm_client: LLMClient | None = None,
    temperature: float = 0.2,
    max_retries: int = 2,
) -> AnalysisResult:
    """Run the structured resume-vs-JD analysis and return a validated `AnalysisResult`.

    Args:
        resume_text: Cleaned resume text.
        job_description: Cleaned job description text.
        config: Optional analysis settings (seniority, tone, recruiter view, etc.).
        llm_client: Optional injected LLMClient (defaults to OpenAILLMClient).
        temperature: Sampling temperature (0.2 by default for consistency).
        max_retries: Number of schema-validation retries on malformed output.
    """
    cfg = config or AnalysisConfig()
    client = llm_client or OpenAILLMClient()

    user_prompt = USER_PROMPT_TEMPLATE.format(
        seniority=cfg.seniority,
        tone=cfg.tone,
        target_role_hint=cfg.target_role.strip() or "Infer from job description",
        company_hint=cfg.company.strip() or "Infer from job description or null",
        include_recruiter_view=str(cfg.include_recruiter_view).lower(),
        include_tailored_summary=str(cfg.include_tailored_summary).lower(),
        job_description=job_description,
        resume_text=resume_text,
    )

    return client.generate_structured(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema=AnalysisResult,
        temperature=temperature,
        max_retries=max_retries,
    )
