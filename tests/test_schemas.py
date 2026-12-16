"""Schema validation tests with valid and malformed JSON payloads."""

from __future__ import annotations

import json
import pytest
from pydantic import ValidationError

from core.schemas import AnalysisResult


def _valid_payload() -> dict:
    return {
        "meta": {
            "candidate_name": "Alex Chen",
            "target_role": "Senior Backend Engineer",
            "company": "NovaScale AI",
        },
        "overall_match_score": 78,
        "score_breakdown": {
            "skills": 80,
            "experience": 75,
            "education": 90,
            "keywords_ats": 72,
            "impact_and_clarity": 82,
        },
        "verdict": {
            "label": "Good Match",
            "summary": "Strong Python and FastAPI background with measurable latency improvements. Adding Docker and Kubernetes experience will close the remaining infrastructure gaps.",
        },
        "skills_matched": [
            {
                "skill": "Python",
                "category": "technical",
                "importance": "must_have",
                "resume_evidence": "Built customer-facing REST APIs in FastAPI",
            }
        ],
        "skills_missing": [
            {
                "skill": "Docker",
                "importance": "must_have",
                "why_it_matters": "Required for containerizing backend services.",
                "how_to_address": "Add a containerized FastAPI project to your portfolio.",
            }
        ],
        "experience_gaps": [
            {
                "requirement": "Async task queues (Celery/SQS)",
                "current_status": "No message queue experience listed",
                "severity": "medium",
                "suggestion": "Highlight any background job processing or add a Celery demo.",
            }
        ],
        "ats_keywords": {
            "found": ["Python", "FastAPI", "PostgreSQL", "pytest"],
            "missing": ["Docker", "Kubernetes", "Celery"],
        },
        "resume_improvements": [
            {
                "section": "Experience",
                "priority": "high",
                "issue": "Bullet lacks scale context for API traffic.",
                "original_text": "Built Django order-management endpoints.",
                "suggested_text": "Developed Django order-management endpoints handling [number] daily transactions.",
                "reason": "Quantifying transaction volume strengthens backend impact.",
            }
        ],
        "red_flags": [],
        "action_plan": [
            "Add Docker and Kubernetes keywords via a hands-on deployment project.",
            "Quantify transaction volume on BrightCart Commerce bullets.",
        ],
        "limitations": "Could not verify production Kubernetes exposure from resume text alone.",
    }


def test_valid_analysis_result_parses() -> None:
    payload = _valid_payload()
    result = AnalysisResult.model_validate_json(json.dumps(payload))
    assert result.overall_match_score == 78
    assert result.verdict.label == "Good Match"
    assert result.skills_matched[0].skill == "Python"


def test_invalid_score_out_of_range_fails() -> None:
    payload = _valid_payload()
    payload["overall_match_score"] = 140
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(payload)


def test_invalid_verdict_label_fails() -> None:
    payload = _valid_payload()
    payload["verdict"]["label"] = "Perfect Match"
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(payload)


def test_malformed_json_fails() -> None:
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate_json("{not valid json")
