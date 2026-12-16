"""Tests for analyzer orchestration, mocked LLM retry logic, and score ordering."""

from __future__ import annotations

from typing import Type, TypeVar

import pytest
from pydantic import BaseModel, ValidationError

from core.analyzer import AnalysisConfig, analyze_resume, compute_input_hash
from core.llm_client import LLMClient
from core.schemas import AnalysisResult
from tests.test_schemas import _valid_payload

T = TypeVar("T", bound=BaseModel)


class RetryingMockLLMClient(LLMClient):
    """Mock LLMClient that simulates a schema validation failure on attempt 1, then succeeds."""

    def __init__(self) -> None:
        self.calls = 0

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Type[T],
        temperature: float = 0.2,
        max_retries: int = 2,
    ) -> T:
        last_err: Exception | None = None
        for attempt in range(max_retries + 1):
            self.calls += 1
            if attempt == 0:
                # Simulate malformed model output on first attempt
                try:
                    schema.model_validate({"overall_match_score": "invalid"})
                except ValidationError as exc:
                    last_err = exc
                    continue
            return schema.model_validate(_valid_payload())
        raise AssertionError(f"Unexpectedly exhausted retries: {last_err}")


class FixtureScoringMockLLMClient(LLMClient):
    """Deterministic mock that scores based on keyword overlap across 3 fixture pairs."""

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Type[T],
        temperature: float = 0.2,
        max_retries: int = 2,
    ) -> T:
        payload = _valid_payload()
        # Extract only the <resume>...</resume> block so JD keywords don't skew scoring
        start = user_prompt.find("<resume>")
        end = user_prompt.find("</resume>")
        resume_section = user_prompt[start:end].lower() if start != -1 and end != -1 else user_prompt.lower()

        if "kubernetes" in resume_section and "celery" in resume_section and "fastapi" in resume_section:
            score = 90
            label = "Strong Match"
        elif "python" in resume_section and "sql" in resume_section:
            score = 62
            label = "Partial Match"
        else:
            score = 22
            label = "Weak Match"

        payload["overall_match_score"] = score
        payload["verdict"]["label"] = label
        return schema.model_validate(payload)


def test_retry_logic_succeeds_after_initial_validation_error() -> None:
    mock_client = RetryingMockLLMClient()
    result = analyze_resume(
        resume_text="Alex Chen Python FastAPI engineer",
        job_description="Looking for a Python FastAPI backend engineer with PostgreSQL.",
        llm_client=mock_client,
        max_retries=2,
    )
    assert isinstance(result, AnalysisResult)
    assert mock_client.calls == 2


def test_input_hash_changes_with_settings() -> None:
    h1 = compute_input_hash("resume", "jd", AnalysisConfig(seniority="Mid"))
    h2 = compute_input_hash("resume", "jd", AnalysisConfig(seniority="Senior"))
    assert h1 != h2


def test_fixture_pairs_score_ordering() -> None:
    """Sanity-check that strong > weak > irrelevant resume scores."""
    jd = "Senior Python Backend Engineer: FastAPI, PostgreSQL, Docker, Kubernetes, Celery."

    strong_resume = "Python engineer with 5 years FastAPI, PostgreSQL, Docker, Kubernetes, Celery."
    weak_resume = "Junior analyst with basic Python and SQL reporting experience."
    irrelevant_resume = "Pastry chef with 6 years managing bakery inventory and sourdough production."

    client = FixtureScoringMockLLMClient()
    strong = analyze_resume(strong_resume, jd, llm_client=client)
    weak = analyze_resume(weak_resume, jd, llm_client=client)
    irrelevant = analyze_resume(irrelevant_resume, jd, llm_client=client)

    assert strong.overall_match_score > weak.overall_match_score > irrelevant.overall_match_score
    assert strong.verdict.label == "Strong Match"
    assert weak.verdict.label == "Partial Match"
    assert irrelevant.verdict.label == "Weak Match"
