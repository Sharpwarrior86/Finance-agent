"""
Unit tests for the tone escalation engine.
"""

import pytest

from app.models.schemas import EscalationStage, ToneType
from app.services.tone_engine import (
    get_tone_config,
    get_prompt_fragment,
    get_subject_prefix,
    get_all_tone_descriptions,
)


class TestGetToneConfig:
    """Tests for tone configuration retrieval."""

    def test_stage_1_config(self):
        config = get_tone_config(EscalationStage.STAGE_1)
        assert config["tone"] == ToneType.WARM_FRIENDLY
        assert config["label"] == "Warm & Friendly"
        assert config["urgency_level"] == "low"

    def test_stage_2_config(self):
        config = get_tone_config(EscalationStage.STAGE_2)
        assert config["tone"] == ToneType.POLITE_FIRM
        assert config["urgency_level"] == "medium"

    def test_stage_3_config(self):
        config = get_tone_config(EscalationStage.STAGE_3)
        assert config["tone"] == ToneType.FORMAL_SERIOUS
        assert config["urgency_level"] == "high"
        assert "48 hours" in config["response_deadline"]

    def test_stage_4_config(self):
        config = get_tone_config(EscalationStage.STAGE_4)
        assert config["tone"] == ToneType.STERN_URGENT
        assert config["urgency_level"] == "critical"
        assert "24 hours" in config["response_deadline"]

    def test_escalation_config(self):
        config = get_tone_config(EscalationStage.ESCALATION)
        assert config["tone"] == ToneType.ESCALATED
        assert config["prompt_fragment"] == ""  # No LLM call
        assert config["urgency_level"] == "escalated"


class TestGetPromptFragment:
    """Tests for prompt fragment retrieval."""

    def test_stage_1_prompt(self):
        fragment = get_prompt_fragment(EscalationStage.STAGE_1)
        assert "warm" in fragment.lower() or "friendly" in fragment.lower()

    def test_stage_4_prompt(self):
        fragment = get_prompt_fragment(EscalationStage.STAGE_4)
        assert "final" in fragment.lower() or "urgent" in fragment.lower()

    def test_escalation_empty_prompt(self):
        fragment = get_prompt_fragment(EscalationStage.ESCALATION)
        assert fragment == ""


class TestGetSubjectPrefix:
    """Tests for subject prefix retrieval."""

    def test_stage_1_prefix(self):
        prefix = get_subject_prefix(EscalationStage.STAGE_1)
        assert prefix == "Friendly Reminder"

    def test_stage_4_prefix(self):
        prefix = get_subject_prefix(EscalationStage.STAGE_4)
        assert prefix == "FINAL NOTICE"


class TestGetAllDescriptions:
    """Tests for tone description summary."""

    def test_all_stages_present(self):
        descriptions = get_all_tone_descriptions()
        assert len(descriptions) == 4  # 4 tone stages (escalation handled separately)
        assert "Stage 1" in descriptions
        assert "Stage 4" in descriptions

    def test_description_structure(self):
        descriptions = get_all_tone_descriptions()
        for stage, desc in descriptions.items():
            assert "label" in desc
            assert "description" in desc
            assert "urgency" in desc
