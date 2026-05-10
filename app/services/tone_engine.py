"""
Tone escalation engine.

Manages the communication tone characteristics for each escalation stage.
Provides tone descriptions, prompt fragments, and validation for email generation.
"""

from app.models.schemas import EscalationStage, ToneType


# =============================================================================
# Tone Configuration
# =============================================================================

TONE_CONFIG = {
    EscalationStage.STAGE_1: {
        "tone": ToneType.WARM_FRIENDLY,
        "label": "Warm & Friendly",
        "description": "Gentle reminder assuming payment oversight",
        "characteristics": [
            "Assumes payment was simply overlooked",
            "Uses positive, encouraging wording",
            "Gentle and non-confrontational",
            "Expresses gratitude for the business relationship",
            "Offers help if there are questions",
        ],
        "prompt_fragment": (
            "Write in a warm, friendly tone. Assume the payment was simply "
            "overlooked. Use positive language and express appreciation for "
            "the client relationship. Keep it light and helpful — this is a "
            "gentle nudge, not a demand."
        ),
        "subject_prefix": "Friendly Reminder",
        "urgency_level": "low",
        "response_deadline": None,
    },
    EscalationStage.STAGE_2: {
        "tone": ToneType.POLITE_FIRM,
        "label": "Polite but Firm",
        "description": "Requests confirmation with slight urgency increase",
        "characteristics": [
            "Requests payment confirmation",
            "Acknowledges previous reminder was sent",
            "Slightly increased urgency",
            "Remains respectful and professional",
            "Asks for a response or update",
        ],
        "prompt_fragment": (
            "Write in a polite but firm tone. Acknowledge that a previous "
            "reminder was sent. Request confirmation of payment status. "
            "The urgency should be slightly elevated — make it clear this "
            "needs attention, but remain respectful."
        ),
        "subject_prefix": "Payment Reminder",
        "urgency_level": "medium",
        "response_deadline": "within 5 business days",
    },
    EscalationStage.STAGE_3: {
        "tone": ToneType.FORMAL_SERIOUS,
        "label": "Formal & Serious",
        "description": "Highlights concern about delayed payment and business impact",
        "characteristics": [
            "Highlights concern about delayed payment",
            "References business impact of non-payment",
            "Requests response within 48 hours",
            "More formal and structured language",
            "Mentions this is a third follow-up",
        ],
        "prompt_fragment": (
            "Write in a formal, serious tone. Express concern about the "
            "continued delay in payment. Reference the potential impact on "
            "the business relationship. Request a response within 48 hours. "
            "Use structured, professional language."
        ),
        "subject_prefix": "Important: Payment Overdue",
        "urgency_level": "high",
        "response_deadline": "within 48 hours",
    },
    EscalationStage.STAGE_4: {
        "tone": ToneType.STERN_URGENT,
        "label": "Stern & Urgent",
        "description": "Final reminder with escalation warning",
        "characteristics": [
            "Final reminder — clear and direct",
            "Warns of potential escalation to legal/recovery team",
            "Requests immediate action",
            "Maintains professionalism (no threatening language)",
            "States consequences clearly",
        ],
        "prompt_fragment": (
            "Write in a stern, urgent tone. This is the FINAL reminder before "
            "escalation. Clearly state that failure to respond may result in "
            "the account being escalated to the recovery/legal review team. "
            "Request immediate action. Be direct but professional — do NOT "
            "use threatening or aggressive language."
        ),
        "subject_prefix": "FINAL NOTICE",
        "urgency_level": "critical",
        "response_deadline": "within 24 hours",
    },
}


def get_tone_config(stage: EscalationStage) -> dict:
    """
    Get the full tone configuration for a given escalation stage.

    Args:
        stage: The escalation stage

    Returns:
        Dictionary with tone details, prompt fragments, etc.
    """
    if stage == EscalationStage.ESCALATION:
        return {
            "tone": ToneType.ESCALATED,
            "label": "Escalated — Human Review",
            "description": "Account requires manual human review",
            "characteristics": [
                "No automated email should be generated",
                "Account flagged for finance/legal team",
                "Full communication history attached",
            ],
            "prompt_fragment": "",  # No LLM call for escalated accounts
            "subject_prefix": "",
            "urgency_level": "escalated",
            "response_deadline": None,
        }
    return TONE_CONFIG.get(stage, TONE_CONFIG[EscalationStage.STAGE_1])


def get_prompt_fragment(stage: EscalationStage) -> str:
    """Get the tone prompt fragment for LLM email generation."""
    config = get_tone_config(stage)
    return config["prompt_fragment"]


def get_subject_prefix(stage: EscalationStage) -> str:
    """Get the email subject prefix for a given stage."""
    config = get_tone_config(stage)
    return config["subject_prefix"]


def get_all_tone_descriptions() -> dict[str, dict]:
    """Get a summary of all tone configurations for reference."""
    descriptions = {}
    for stage, config in TONE_CONFIG.items():
        descriptions[f"Stage {stage.value}"] = {
            "label": config["label"],
            "description": config["description"],
            "urgency": config["urgency_level"],
            "deadline": config["response_deadline"],
        }
    return descriptions
