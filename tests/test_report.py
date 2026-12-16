"""Tests for Markdown and JSON report export."""

from __future__ import annotations

import json

from core.prompts import PROMPT_VERSION
from core.report import to_json, to_markdown
from core.schemas import AnalysisResult
from tests.test_schemas import _valid_payload


def test_markdown_export_includes_key_sections_and_prompt_version() -> None:
    result = AnalysisResult.model_validate(_valid_payload())
    md = to_markdown(result)
    assert "ResumeLens Analysis Report" in md
    assert "78/100" in md
    assert "Good Match" in md
    assert PROMPT_VERSION in md


def test_json_export_is_valid_json() -> None:
    result = AnalysisResult.model_validate(_valid_payload())
    raw = to_json(result)
    parsed = json.loads(raw)
    assert parsed["overall_match_score"] == 78
    assert parsed["_export_meta"]["prompt_version"] == PROMPT_VERSION
