"""
Overdue detection engine.

Calculates days overdue for each invoice and assigns the appropriate
escalation stage based on the mandatory escalation matrix.
"""

import logging
from datetime import date
from typing import Optional

from app.models.schemas import (
    Invoice,
    OverdueInvoice,
    EscalationStage,
    ToneType,
)

logger = logging.getLogger(__name__)


# =============================================================================
# Escalation Matrix
# =============================================================================

ESCALATION_MATRIX = [
    # (min_days, max_days, stage, tone)
    (1, 7, EscalationStage.STAGE_1, ToneType.WARM_FRIENDLY),
    (8, 14, EscalationStage.STAGE_2, ToneType.POLITE_FIRM),
    (15, 21, EscalationStage.STAGE_3, ToneType.FORMAL_SERIOUS),
    (22, 30, EscalationStage.STAGE_4, ToneType.STERN_URGENT),
]


def calculate_days_overdue(due_date: date, reference_date: Optional[date] = None) -> int:
    """
    Calculate the number of days an invoice is overdue.

    Args:
        due_date: The payment due date
        reference_date: The reference date (defaults to today)

    Returns:
        Number of days overdue (0 or negative means not overdue)
    """
    if reference_date is None:
        reference_date = date.today()

    return (reference_date - due_date).days


def determine_stage(days_overdue: int) -> tuple[EscalationStage, ToneType, bool]:
    """
    Determine the escalation stage, tone, and escalation flag.

    Args:
        days_overdue: Number of days past the due date

    Returns:
        Tuple of (stage, tone, is_escalated)
    """
    if days_overdue <= 0:
        # Not overdue — shouldn't reach here, but handle gracefully
        return EscalationStage.STAGE_1, ToneType.WARM_FRIENDLY, False

    for min_days, max_days, stage, tone in ESCALATION_MATRIX:
        if min_days <= days_overdue <= max_days:
            return stage, tone, False

    # 30+ days → Escalation (human review)
    return EscalationStage.ESCALATION, ToneType.ESCALATED, True


def detect_overdue_invoices(
    invoices: list[Invoice],
    reference_date: Optional[date] = None,
) -> tuple[list[OverdueInvoice], list[Invoice]]:
    """
    Process a list of invoices and identify overdue ones.

    Args:
        invoices: List of validated invoices
        reference_date: Reference date for overdue calculation (defaults to today)

    Returns:
        Tuple of (overdue_invoices, not_overdue_invoices)
    """
    overdue: list[OverdueInvoice] = []
    not_overdue: list[Invoice] = []

    for invoice in invoices:
        days = calculate_days_overdue(invoice.due_date, reference_date)

        if days <= 0:
            not_overdue.append(invoice)
            logger.debug(
                f"Invoice {invoice.invoice_id}: Not overdue (due in {abs(days)} days)"
            )
            continue

        stage, tone, is_escalated = determine_stage(days)

        overdue_invoice = OverdueInvoice(
            invoice=invoice,
            days_overdue=days,
            stage=stage,
            tone=tone,
            is_escalated=is_escalated,
        )
        overdue.append(overdue_invoice)

        log_msg = (
            f"Invoice {invoice.invoice_id}: {days} days overdue → "
            f"Stage {stage.value} ({tone.value})"
        )
        if is_escalated:
            log_msg += " [ESCALATION REQUIRED]"
        logger.info(log_msg)

    logger.info(
        f"Overdue detection complete: {len(overdue)} overdue, "
        f"{len(not_overdue)} current, "
        f"{sum(1 for o in overdue if o.is_escalated)} escalated"
    )
    return overdue, not_overdue


def get_stage_summary(overdue_invoices: list[OverdueInvoice]) -> dict[str, int]:
    """
    Get a count summary of invoices by escalation stage.

    Returns:
        Dictionary mapping stage name to count
    """
    summary: dict[str, int] = {
        "Stage 1 (Warm & Friendly)": 0,
        "Stage 2 (Polite but Firm)": 0,
        "Stage 3 (Formal & Serious)": 0,
        "Stage 4 (Stern & Urgent)": 0,
        "Escalation (Human Review)": 0,
    }

    stage_keys = {
        EscalationStage.STAGE_1: "Stage 1 (Warm & Friendly)",
        EscalationStage.STAGE_2: "Stage 2 (Polite but Firm)",
        EscalationStage.STAGE_3: "Stage 3 (Formal & Serious)",
        EscalationStage.STAGE_4: "Stage 4 (Stern & Urgent)",
        EscalationStage.ESCALATION: "Escalation (Human Review)",
    }

    for inv in overdue_invoices:
        key = stage_keys.get(inv.stage, "Unknown")
        summary[key] = summary.get(key, 0) + 1

    return summary
