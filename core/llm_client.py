"""LLM client abstraction with OpenAI and Groq (free-tier) support.

Wrapping the LLM behind `LLMClient` keeps the rest of the app provider-agnostic,
so OpenAI, Groq, Anthropic, or Gemini can be swapped in without touching UI or
analysis orchestration code.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Type, TypeVar

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"


class LLMServiceError(Exception):
    """Base exception for user-friendly LLM errors (never expose raw stack traces)."""


class MissingAPIKeyError(LLMServiceError):
    """Raised when the required API key environment variable is missing."""


class LLMRateLimitError(LLMServiceError):
    """Raised when the LLM provider rate-limits requests."""


class LLMTimeoutError(LLMServiceError):
    """Raised when the LLM provider request times out."""


class LLMClient(ABC):
    """Abstract interface for structured-output LLM providers."""

    @abstractmethod
    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Type[T],
        temperature: float = 0.2,
        max_retries: int = 2,
    ) -> T:
        """Send prompts to the LLM and return a validated Pydantic model instance."""


COMPACT_ANALYSIS_JSON_SHAPE = """{
  "meta": {"candidate_name": "string|null", "target_role": "string", "company": "string|null"},
  "overall_match_score": 0-100,
  "score_breakdown": {"skills": 0-100, "experience": 0-100, "education": 0-100, "keywords_ats": 0-100, "impact_and_clarity": 0-100},
  "verdict": {"label": "Strong Match|Good Match|Partial Match|Weak Match", "summary": "string (<=60 words)"},
  "skills_matched": [{"skill": "str", "category": "technical|tool|soft|domain", "importance": "must_have|nice_to_have", "resume_evidence": "str"}],
  "skills_missing": [{"skill": "str", "importance": "must_have|nice_to_have", "why_it_matters": "str", "how_to_address": "str"}],
  "experience_gaps": [{"requirement": "str", "current_status": "str", "severity": "high|medium|low", "suggestion": "str"}],
  "ats_keywords": {"found": ["str"], "missing": ["str"]},
  "resume_improvements": [{"section": "Summary|Experience|Skills|Education|Projects|Formatting|Other", "priority": "high|medium|low", "issue": "str", "original_text": "str|null", "suggested_text": "str|null", "reason": "str"}],
  "red_flags": ["str"],
  "action_plan": ["str (top 5)"],
  "limitations": "str",
  "recruiter_view": {"recommendation": "Strong Hire|Hire|Maybe|Pass", "strengths": ["str"], "risks": ["str"], "interview_questions": ["str (5)"]} | null,
  "tailored_summary": "string|null"
}"""


def _extract_json_text(raw: str) -> str:
    """Extract a JSON object string from raw LLM output (stripping markdown fences if any)."""
    text = raw.strip()
    if "```" in text:
        # Strip ```json ... ``` wrappers
        parts = text.split("```")
        for part in parts:
            candidate = part.strip()
            if candidate.startswith("json"):
                candidate = candidate[4:].strip()
            if candidate.startswith("{") and candidate.endswith("}"):
                return candidate
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


class OpenAILLMClient(LLMClient):
    """OpenAI-compatible client supporting both OpenAI and Groq API keys."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        explicit_key = (api_key or "").strip()
        openai_env_key = os.getenv("OPENAI_API_KEY", "").strip()
        groq_env_key = os.getenv("GROQ_API_KEY", "").strip()

        resolved_key = explicit_key or groq_env_key or openai_env_key
        if not resolved_key:
            raise MissingAPIKeyError(
                "API key not found. Add GROQ_API_KEY or OPENAI_API_KEY to your .env file "
                "or enter it in the sidebar settings."
            )

        # Auto-detect Groq keys (gsk_...) vs OpenAI keys (sk-...)
        self.is_groq = resolved_key.startswith("gsk_") or (
            not explicit_key and bool(groq_env_key) and not openai_env_key
        )

        if self.is_groq:
            self.provider_name = "Groq"
            self.model = model or os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip()
            self.client = OpenAI(api_key=resolved_key, base_url=GROQ_BASE_URL, timeout=timeout)
        else:
            self.provider_name = "OpenAI"
            self.model = model or os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip()
            self.client = OpenAI(api_key=resolved_key, timeout=timeout)

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Type[T],
        temperature: float = 0.2,
        max_retries: int = 2,
    ) -> T:
        """Call the LLM with JSON schema enforcement and retry on validation errors."""
        effective_system = system_prompt
        if self.is_groq:
            # Use compact schema shape to stay well within Groq's free-tier per-request token limit
            effective_system = (
                f"{system_prompt}\n\n"
                "### REQUIRED JSON STRUCTURE\n"
                "Return ONLY valid JSON matching this exact structure:\n"
                f"{COMPACT_ANALYSIS_JSON_SHAPE}"
            )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": effective_system},
            {"role": "user", "content": user_prompt},
        ]

        last_error: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                if self.is_groq:
                    extra = {"reasoning_effort": "low"} if "gpt-oss" in self.model else None
                    completion = self.client.chat.completions.create(
                        model=self.model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=3500,
                        extra_body=extra,
                    )
                    raw_content = completion.choices[0].message.content or ""
                    return schema.model_validate_json(_extract_json_text(raw_content))

                completion = self.client.beta.chat.completions.parse(
                    model=self.model,
                    messages=messages,
                    response_format=schema,
                    temperature=temperature,
                )
                message = completion.choices[0].message
                if getattr(message, "parsed", None) is not None:
                    return message.parsed  # type: ignore[return-value]

                raw_content = message.content or ""
                return schema.model_validate_json(raw_content)

            except AuthenticationError as exc:
                raise MissingAPIKeyError(
                    f"Your {self.provider_name} API key appears invalid or expired. "
                    "Please check your .env file."
                ) from exc
            except RateLimitError as exc:
                raise LLMRateLimitError(
                    f"{self.provider_name} rate limit reached. Please wait a few seconds and try again."
                ) from exc
            except APITimeoutError as exc:
                raise LLMTimeoutError(
                    "The AI analysis timed out. Please try again in a moment."
                ) from exc
            except APIConnectionError as exc:
                raise LLMServiceError(
                    f"Could not reach the {self.provider_name} API. Check your internet connection and try again."
                ) from exc
            except (ValidationError, ValueError) as exc:
                last_error = exc
                if attempt < max_retries:
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Your previous JSON response failed schema validation with this error:\n"
                                f"{exc}\n\n"
                                "Please return ONLY corrected, valid JSON matching the schema."
                            ),
                        }
                    )
                    continue
            except APIError as exc:
                status_code = getattr(exc, "status_code", "unknown")
                if status_code == 413:
                    raise LLMServiceError(
                        "Your resume and job description together exceed the AI model's single-request "
                        "token limit. Please shorten the text slightly and try again."
                    ) from exc
                raise LLMServiceError(
                    f"{self.provider_name} returned an error ({status_code}). "
                    "Please try again shortly."
                ) from exc

        raise LLMServiceError(
            f"The AI returned an unexpected response format after {max_retries + 1} attempts. "
            f"Details: {last_error}"
        )
