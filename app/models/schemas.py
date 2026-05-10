"""
Pydantic models for data validation and API schemas.

Defines the core data structures used throughout the application:
- Invoice: Validated invoice record from data sources
- EmailOutput: Structured LLM email generation output
- AuditLogEntry: Audit trail record
- EscalationTicket: Escalation queue item
- ProcessingResult: API response model
"""

import re
from datetime import date, datetime
from typing import Optional
from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator


# =============================================================================
# Enums
# =============================================================================


class EscalationStage(int, Enum):
    """Escalation stages based on days overdue."""
    STAGE_1 = 1  # 1-7 days: Warm & Friendly
    STAGE_2 = 2  # 8-14 days: Polite but Firm
    STAGE_3 = 3  # 15-21 days: Formal & Serious
    STAGE_4 = 4  # 22-30 days: Stern & Urgent
    ESCALATION = 5  # 30+ days: Human Review


class ToneType(str, Enum):
    """Email tone categories."""
    WARM_FRIENDLY = "Warm & Friendly"
    POLITE_FIRM = "Polite but Firm"
    FORMAL_SERIOUS = "Formal & Serious"
    STERN_URGENT = "Stern & Urgent"
    ESCALATED = "Escalated - Human Review"


class SendStatus(str, Enum):
    """Email delivery status."""
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    SIMULATED = "SIMULATED"
    ESCALATED = "ESCALATED"
    SKIPPED = "SKIPPED"


class EmailProvider(str, Enum):
    """Supported email delivery providers."""
    SMTP = "smtp"
    SENDGRID = "sendgrid"
    DRY_RUN = "dry_run"


# =============================================================================
# Core Models
# =============================================================================

EMAIL_REGEX = re.compile(
    r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
)


class Invoice(BaseModel):
    """Validated invoice record from data source."""

    invoice_id: str = Field(..., min_length=1, description="Unique invoice identifier")
    client_name: str = Field(..., min_length=1, description="Client/company name")
    amount_due: float = Field(..., gt=0, description="Outstanding amount due")
    due_date: date = Field(..., description="Payment due date")
    contact_email: str = Field(..., description="Client contact email")
    follow_up_count: int = Field(default=0, ge=0, description="Number of prior follow-ups")
    payment_link: Optional[str] = Field(default=None, description="Payment URL")
    account_manager: Optional[str] = Field(default=None, description="Assigned account manager")

    @field_validator("contact_email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        """Validate email format."""
        v = v.strip().lower()
        if not EMAIL_REGEX.match(v):
            raise ValueError(f"Invalid email format: {v}")
        return v

    @field_validator("invoice_id")
    @classmethod
    def clean_invoice_id(cls, v: str) -> str:
        """Strip whitespace from invoice ID."""
        return v.strip()

    @field_validator("client_name")
    @classmethod
    def clean_client_name(cls, v: str) -> str:
        """Strip whitespace from client name."""
        return v.strip()

    @field_validator("due_date", mode="before")
    @classmethod
    def parse_due_date(cls, v):
        """Parse various date formats."""
        if isinstance(v, date):
            return v
        if isinstance(v, datetime):
            return v.date()
        if isinstance(v, str):
            v = v.strip()
            for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"):
                try:
                    return datetime.strptime(v, fmt).date()
                except ValueError:
                    continue
            raise ValueError(f"Cannot parse date: {v}")
        raise ValueError(f"Invalid date type: {type(v)}")


class OverdueInvoice(BaseModel):
    """Invoice enriched with overdue information."""

    invoice: Invoice
    days_overdue: int = Field(..., ge=0, description="Number of days past due")
    stage: EscalationStage = Field(..., description="Assigned escalation stage")
    tone: ToneType = Field(..., description="Required email tone")
    is_escalated: bool = Field(default=False, description="Whether flagged for human review")


class EmailOutput(BaseModel):
    """Structured output from LLM email generation."""

    subject: str = Field(..., min_length=1, description="Email subject line")
    body: str = Field(..., min_length=1, description="Email body content")
    tone: str = Field(..., description="Tone used in generation")
    stage: int = Field(..., ge=1, le=5, description="Escalation stage")


class AuditLogEntry(BaseModel):
    """Audit trail record for every generated communication."""

    timestamp: datetime = Field(default_factory=datetime.utcnow)
    invoice_id: str
    client_name: str
    contact_email: str
    stage: int
    tone: str
    send_status: SendStatus
    generated_subject: str = ""
    generated_body: str = ""
    delivery_provider: str = ""
    retry_count: int = 0
    error_message: str = ""
    days_overdue: int = 0


class EscalationTicket(BaseModel):
    """Escalation queue item for accounts requiring human review."""

    invoice_id: str
    client_name: str
    contact_email: str
    amount_due: float
    due_date: date
    days_overdue: int
    follow_up_count: int
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "OPEN"  # OPEN, IN_REVIEW, RESOLVED
    notes: str = ""
    communication_history: list[dict] = Field(default_factory=list)


class ValidationError(BaseModel):
    """Record of a validation failure during data ingestion."""

    row_index: int
    invoice_id: Optional[str] = None
    field: str
    error: str
    raw_data: dict = Field(default_factory=dict)


# =============================================================================
# API Request/Response Models
# =============================================================================


class ProcessInvoicesRequest(BaseModel):
    """Request body for the process-invoices endpoint."""

    source: str = Field(..., description="Path to data source file")
    dry_run: Optional[bool] = Field(default=None, description="Override dry-run setting")


class ProcessingResult(BaseModel):
    """Response for the process-invoices endpoint."""

    processed: int = 0
    emails_generated: int = 0
    escalated: int = 0
    failed: int = 0
    validation_errors: int = 0
    details: list[dict] = Field(default_factory=list)


class AuditLogFilter(BaseModel):
    """Query filters for audit log retrieval."""

    invoice_id: Optional[str] = None
    stage: Optional[int] = None
    send_status: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    limit: int = Field(default=100, ge=1, le=1000)
    offset: int = Field(default=0, ge=0)
