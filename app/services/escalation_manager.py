"""
Escalation management module.

Handles accounts overdue beyond 30 days by creating escalation tickets,
stopping automated emails, and notifying the finance/legal team.
"""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.database import EscalationRecord, get_db
from app.models.schemas import OverdueInvoice, EscalationTicket
from app.services.audit_logger import get_communication_history

logger = logging.getLogger(__name__)


def create_escalation_ticket(
    overdue_invoice: OverdueInvoice,
    db: Optional[Session] = None,
) -> EscalationTicket:
    """
    Create an escalation ticket for an account requiring human review.

    Args:
        overdue_invoice: The overdue invoice data
        db: Optional database session

    Returns:
        The created EscalationTicket
    """
    close_db = False
    if db is None:
        db = get_db()
        close_db = True

    invoice = overdue_invoice.invoice

    try:
        # Check if escalation already exists
        existing = (
            db.query(EscalationRecord)
            .filter(
                EscalationRecord.invoice_id == invoice.invoice_id,
                EscalationRecord.status.in_(["OPEN", "IN_REVIEW"]),
            )
            .first()
        )

        if existing:
            logger.info(
                f"Escalation already exists for {invoice.invoice_id} (status: {existing.status})"
            )
            return EscalationTicket(
                invoice_id=existing.invoice_id,
                client_name=existing.client_name,
                contact_email=existing.contact_email,
                amount_due=existing.amount_due,
                due_date=existing.due_date,
                days_overdue=existing.days_overdue,
                follow_up_count=invoice.follow_up_count,
                created_at=existing.created_at,
                status=existing.status,
            )

        # Get communication history
        comm_history = get_communication_history(invoice.invoice_id, db=db)

        # Create new escalation record
        record = EscalationRecord(
            invoice_id=invoice.invoice_id,
            client_name=invoice.client_name,
            contact_email=invoice.contact_email,
            amount_due=invoice.amount_due,
            due_date=invoice.due_date,
            days_overdue=overdue_invoice.days_overdue,
            follow_up_count=invoice.follow_up_count,
            status="OPEN",
        )
        db.add(record)
        db.commit()
        db.refresh(record)

        logger.warning(
            f"ESCALATION CREATED: Invoice {invoice.invoice_id} | "
            f"Client: {invoice.client_name} | "
            f"Amount: ₹{invoice.amount_due:,.2f} | "
            f"Days overdue: {overdue_invoice.days_overdue}"
        )

        return EscalationTicket(
            invoice_id=record.invoice_id,
            client_name=record.client_name,
            contact_email=record.contact_email,
            amount_due=record.amount_due,
            due_date=record.due_date,
            days_overdue=record.days_overdue,
            follow_up_count=record.follow_up_count,
            created_at=record.created_at,
            status=record.status,
            communication_history=comm_history,
        )

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to create escalation ticket: {e}")
        raise
    finally:
        if close_db:
            db.close()


def get_open_escalations(db: Optional[Session] = None) -> list[dict]:
    """Get all open escalation tickets."""
    close_db = False
    if db is None:
        db = get_db()
        close_db = True

    try:
        records = (
            db.query(EscalationRecord)
            .filter(EscalationRecord.status.in_(["OPEN", "IN_REVIEW"]))
            .order_by(EscalationRecord.created_at.desc())
            .all()
        )

        return [
            {
                "id": r.id,
                "invoice_id": r.invoice_id,
                "client_name": r.client_name,
                "contact_email": r.contact_email,
                "amount_due": r.amount_due,
                "due_date": r.due_date.isoformat() if r.due_date else None,
                "days_overdue": r.days_overdue,
                "follow_up_count": r.follow_up_count,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "status": r.status,
                "notes": r.notes,
            }
            for r in records
        ]
    finally:
        if close_db:
            db.close()


def resolve_escalation(
    invoice_id: str,
    notes: str = "",
    db: Optional[Session] = None,
) -> bool:
    """Mark an escalation as resolved."""
    close_db = False
    if db is None:
        db = get_db()
        close_db = True

    try:
        record = (
            db.query(EscalationRecord)
            .filter(
                EscalationRecord.invoice_id == invoice_id,
                EscalationRecord.status.in_(["OPEN", "IN_REVIEW"]),
            )
            .first()
        )

        if not record:
            logger.warning(f"No open escalation found for {invoice_id}")
            return False

        record.status = "RESOLVED"
        record.notes = notes
        record.resolved_at = datetime.utcnow()
        db.commit()

        logger.info(f"Escalation resolved: {invoice_id}")
        return True

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to resolve escalation: {e}")
        raise
    finally:
        if close_db:
            db.close()


def get_escalation_count(db: Optional[Session] = None) -> int:
    """Get count of open escalations."""
    close_db = False
    if db is None:
        db = get_db()
        close_db = True
    try:
        return (
            db.query(EscalationRecord)
            .filter(EscalationRecord.status.in_(["OPEN", "IN_REVIEW"]))
            .count()
        )
    finally:
        if close_db:
            db.close()
