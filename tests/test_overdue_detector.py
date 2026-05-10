"""
Unit tests for the overdue detection engine.
"""

import pytest
from datetime import date, timedelta

from app.models.schemas import Invoice, EscalationStage, ToneType
from app.services.overdue_detector import (
    calculate_days_overdue,
    determine_stage,
    detect_overdue_invoices,
    get_stage_summary,
)


def make_invoice(due_date: date, invoice_id: str = "TEST-001") -> Invoice:
    """Helper to create a test invoice."""
    return Invoice(
        invoice_id=invoice_id,
        client_name="Test Client",
        amount_due=10000.00,
        due_date=due_date,
        contact_email="test@example.com",
        follow_up_count=0,
    )


class TestCalculateDaysOverdue:
    """Tests for days overdue calculation."""

    def test_overdue_by_5_days(self):
        ref = date(2025, 5, 10)
        due = date(2025, 5, 5)
        assert calculate_days_overdue(due, ref) == 5

    def test_due_today(self):
        ref = date(2025, 5, 10)
        assert calculate_days_overdue(ref, ref) == 0

    def test_not_yet_due(self):
        ref = date(2025, 5, 10)
        due = date(2025, 5, 15)
        assert calculate_days_overdue(due, ref) == -5

    def test_overdue_by_30_days(self):
        ref = date(2025, 5, 10)
        due = date(2025, 4, 10)
        assert calculate_days_overdue(due, ref) == 30

    def test_leap_year(self):
        ref = date(2024, 3, 1)  # 2024 is a leap year
        due = date(2024, 2, 28)
        assert calculate_days_overdue(due, ref) == 2  # Feb 28 → Mar 1 = 2 days

    def test_month_boundary(self):
        ref = date(2025, 4, 1)
        due = date(2025, 3, 31)
        assert calculate_days_overdue(due, ref) == 1


class TestDetermineStage:
    """Tests for escalation stage determination."""

    def test_stage_1_day_1(self):
        stage, tone, esc = determine_stage(1)
        assert stage == EscalationStage.STAGE_1
        assert tone == ToneType.WARM_FRIENDLY
        assert esc is False

    def test_stage_1_day_7(self):
        stage, tone, esc = determine_stage(7)
        assert stage == EscalationStage.STAGE_1
        assert tone == ToneType.WARM_FRIENDLY
        assert esc is False

    def test_stage_2_day_8(self):
        stage, tone, esc = determine_stage(8)
        assert stage == EscalationStage.STAGE_2
        assert tone == ToneType.POLITE_FIRM
        assert esc is False

    def test_stage_2_day_14(self):
        stage, tone, esc = determine_stage(14)
        assert stage == EscalationStage.STAGE_2

    def test_stage_3_day_15(self):
        stage, tone, esc = determine_stage(15)
        assert stage == EscalationStage.STAGE_3
        assert tone == ToneType.FORMAL_SERIOUS

    def test_stage_3_day_21(self):
        stage, tone, esc = determine_stage(21)
        assert stage == EscalationStage.STAGE_3

    def test_stage_4_day_22(self):
        stage, tone, esc = determine_stage(22)
        assert stage == EscalationStage.STAGE_4
        assert tone == ToneType.STERN_URGENT

    def test_stage_4_day_30(self):
        stage, tone, esc = determine_stage(30)
        assert stage == EscalationStage.STAGE_4

    def test_escalation_day_31(self):
        stage, tone, esc = determine_stage(31)
        assert stage == EscalationStage.ESCALATION
        assert tone == ToneType.ESCALATED
        assert esc is True

    def test_escalation_day_60(self):
        stage, tone, esc = determine_stage(60)
        assert stage == EscalationStage.ESCALATION
        assert esc is True

    def test_not_overdue(self):
        stage, tone, esc = determine_stage(0)
        assert esc is False

    def test_negative_days(self):
        stage, tone, esc = determine_stage(-5)
        assert esc is False


class TestDetectOverdueInvoices:
    """Tests for the full overdue detection pipeline."""

    def test_filters_not_overdue(self):
        ref = date(2025, 5, 10)
        invoices = [
            make_invoice(date(2025, 5, 15), "FUTURE"),  # Not overdue
            make_invoice(date(2025, 5, 5), "OVERDUE"),  # 5 days overdue
        ]
        overdue, not_overdue = detect_overdue_invoices(invoices, ref)
        assert len(overdue) == 1
        assert len(not_overdue) == 1
        assert overdue[0].invoice.invoice_id == "OVERDUE"

    def test_correct_stage_assignment(self):
        ref = date(2025, 5, 10)
        invoices = [
            make_invoice(date(2025, 5, 5), "STAGE1"),   # 5 days
            make_invoice(date(2025, 4, 30), "STAGE2"),  # 10 days
            make_invoice(date(2025, 4, 22), "STAGE3"),  # 18 days
            make_invoice(date(2025, 4, 15), "STAGE4"),  # 25 days
            make_invoice(date(2025, 4, 1), "ESC"),      # 39 days
        ]
        overdue, _ = detect_overdue_invoices(invoices, ref)
        assert len(overdue) == 5

        stages = {o.invoice.invoice_id: o.stage for o in overdue}
        assert stages["STAGE1"] == EscalationStage.STAGE_1
        assert stages["STAGE2"] == EscalationStage.STAGE_2
        assert stages["STAGE3"] == EscalationStage.STAGE_3
        assert stages["STAGE4"] == EscalationStage.STAGE_4
        assert stages["ESC"] == EscalationStage.ESCALATION

    def test_escalation_flag(self):
        ref = date(2025, 5, 10)
        invoices = [make_invoice(date(2025, 3, 1), "OLD")]
        overdue, _ = detect_overdue_invoices(invoices, ref)
        assert overdue[0].is_escalated is True

    def test_empty_list(self):
        overdue, not_overdue = detect_overdue_invoices([])
        assert len(overdue) == 0
        assert len(not_overdue) == 0


class TestGetStageSummary:
    """Tests for stage summary."""

    def test_summary_counts(self):
        ref = date(2025, 5, 10)
        invoices = [
            make_invoice(date(2025, 5, 5), "S1a"),
            make_invoice(date(2025, 5, 4), "S1b"),
            make_invoice(date(2025, 4, 30), "S2"),
            make_invoice(date(2025, 4, 1), "ESC"),
        ]
        overdue, _ = detect_overdue_invoices(invoices, ref)
        summary = get_stage_summary(overdue)

        assert summary["Stage 1 (Warm & Friendly)"] == 2
        assert summary["Stage 2 (Polite but Firm)"] == 1
        assert summary["Escalation (Human Review)"] == 1
