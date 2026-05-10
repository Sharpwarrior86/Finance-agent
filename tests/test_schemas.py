"""
Unit tests for Pydantic schemas validation.
"""

import pytest
from datetime import date
from pydantic import ValidationError

from app.models.schemas import (
    Invoice,
    OverdueInvoice,
    EmailOutput,
    AuditLogEntry,
    EscalationStage,
    ToneType,
    SendStatus,
)


class TestInvoiceModel:
    """Tests for the Invoice Pydantic model."""

    def test_valid_invoice(self):
        inv = Invoice(
            invoice_id="INV-001",
            client_name="Test Client",
            amount_due=5000.00,
            due_date="2025-04-20",
            contact_email="test@example.com",
            follow_up_count=0,
        )
        assert inv.invoice_id == "INV-001"
        assert inv.amount_due == 5000.00
        assert inv.contact_email == "test@example.com"

    def test_invalid_email_rejected(self):
        with pytest.raises(ValidationError):
            Invoice(
                invoice_id="INV-002",
                client_name="Bad Email",
                amount_due=1000,
                due_date="2025-04-20",
                contact_email="not-an-email",
                follow_up_count=0,
            )

    def test_negative_amount_rejected(self):
        with pytest.raises(ValidationError):
            Invoice(
                invoice_id="INV-003",
                client_name="Negative",
                amount_due=-500,
                due_date="2025-04-20",
                contact_email="test@example.com",
                follow_up_count=0,
            )

    def test_zero_amount_rejected(self):
        with pytest.raises(ValidationError):
            Invoice(
                invoice_id="INV-004",
                client_name="Zero",
                amount_due=0,
                due_date="2025-04-20",
                contact_email="test@example.com",
                follow_up_count=0,
            )

    def test_empty_invoice_id_rejected(self):
        with pytest.raises(ValidationError):
            Invoice(
                invoice_id="",
                client_name="Empty ID",
                amount_due=1000,
                due_date="2025-04-20",
                contact_email="test@example.com",
                follow_up_count=0,
            )

    def test_date_parsing_iso_format(self):
        inv = Invoice(
            invoice_id="INV-005",
            client_name="ISO Date",
            amount_due=1000,
            due_date="2025-04-20",
            contact_email="test@example.com",
            follow_up_count=0,
        )
        assert inv.due_date == date(2025, 4, 20)

    def test_date_parsing_slash_format(self):
        inv = Invoice(
            invoice_id="INV-006",
            client_name="Slash Date",
            amount_due=1000,
            due_date="04/20/2025",
            contact_email="test@example.com",
            follow_up_count=0,
        )
        assert inv.due_date == date(2025, 4, 20)

    def test_email_lowercased(self):
        inv = Invoice(
            invoice_id="INV-007",
            client_name="Upper Email",
            amount_due=1000,
            due_date="2025-04-20",
            contact_email="Test@Example.COM",
            follow_up_count=0,
        )
        assert inv.contact_email == "test@example.com"

    def test_optional_fields(self):
        inv = Invoice(
            invoice_id="INV-008",
            client_name="Optional",
            amount_due=1000,
            due_date="2025-04-20",
            contact_email="test@example.com",
            follow_up_count=0,
        )
        assert inv.payment_link is None
        assert inv.account_manager is None

    def test_whitespace_stripping(self):
        inv = Invoice(
            invoice_id="  INV-009  ",
            client_name="  Whitespace Client  ",
            amount_due=1000,
            due_date="2025-04-20",
            contact_email="  test@example.com  ",
            follow_up_count=0,
        )
        assert inv.invoice_id == "INV-009"
        assert inv.client_name == "Whitespace Client"
        assert inv.contact_email == "test@example.com"


class TestEmailOutput:
    """Tests for the EmailOutput model."""

    def test_valid_email_output(self):
        eo = EmailOutput(
            subject="Payment Reminder",
            body="Dear Client, please pay.",
            tone="Warm & Friendly",
            stage=1,
        )
        assert eo.stage == 1

    def test_invalid_stage(self):
        with pytest.raises(ValidationError):
            EmailOutput(
                subject="Test", body="Test", tone="Test", stage=6
            )


class TestEnums:
    """Tests for enum values."""

    def test_escalation_stages(self):
        assert EscalationStage.STAGE_1.value == 1
        assert EscalationStage.ESCALATION.value == 5

    def test_send_status(self):
        assert SendStatus.SUCCESS.value == "SUCCESS"
        assert SendStatus.SIMULATED.value == "SIMULATED"

    def test_tone_types(self):
        assert ToneType.WARM_FRIENDLY.value == "Warm & Friendly"
        assert ToneType.STERN_URGENT.value == "Stern & Urgent"
