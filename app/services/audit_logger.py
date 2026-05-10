"""
Audit logging service.

Writes immutable audit log records to the SQLite database for every
generated communication. Supports querying, filtering, and CSV export.
"""

import csv
import io
import logging
from datetime import date, datetime
from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.database import AuditLog, get_db, get_session_factory
from app.models.schemas import AuditLogEntry, SendStatus

logger = logging.getLogger(__name__)


def write_audit_log(entry: AuditLogEntry, db: Optional[Session] = None) -> int:
    """
    Write an immutable audit log record.

    Args:
        entry: The audit log entry to persist
        db: Optional database session (creates one if not provided)

    Returns:
        The ID of the created audit log record
    """
    close_db = False
    if db is None:
        db = get_db()
        close_db = True

    try:
        record = AuditLog(
            timestamp=entry.timestamp,
            invoice_id=entry.invoice_id,
            client_name=entry.client_name,
            contact_email=entry.contact_email,
            stage=entry.stage,
            tone=entry.tone,
            send_status=entry.send_status.value if isinstance(entry.send_status, SendStatus) else entry.send_status,
            generated_subject=entry.generated_subject,
            generated_body=entry.generated_body,
            delivery_provider=entry.delivery_provider,
            retry_count=entry.retry_count,
            error_message=entry.error_message,
            days_overdue=entry.days_overdue,
        )
        db.add(record)
        db.commit()
        db.refresh(record)

        logger.info(
            f"Audit log written: Invoice {entry.invoice_id} | "
            f"Stage {entry.stage} | Status {entry.send_status}"
        )
        return record.id

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to write audit log: {e}")
        raise
    finally:
        if close_db:
            db.close()


def write_batch_audit_logs(
    entries: list[AuditLogEntry], db: Optional[Session] = None
) -> list[int]:
    """Write multiple audit log records in a single transaction."""
    close_db = False
    if db is None:
        db = get_db()
        close_db = True

    ids = []
    try:
        for entry in entries:
            record = AuditLog(
                timestamp=entry.timestamp,
                invoice_id=entry.invoice_id,
                client_name=entry.client_name,
                contact_email=entry.contact_email,
                stage=entry.stage,
                tone=entry.tone,
                send_status=entry.send_status.value if isinstance(entry.send_status, SendStatus) else entry.send_status,
                generated_subject=entry.generated_subject,
                generated_body=entry.generated_body,
                delivery_provider=entry.delivery_provider,
                retry_count=entry.retry_count,
                error_message=entry.error_message,
                days_overdue=entry.days_overdue,
            )
            db.add(record)
            db.flush()
            ids.append(record.id)

        db.commit()
        logger.info(f"Batch audit log: {len(ids)} records written")
        return ids

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to write batch audit logs: {e}")
        raise
    finally:
        if close_db:
            db.close()


def query_audit_logs(
    invoice_id: Optional[str] = None,
    stage: Optional[int] = None,
    send_status: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = 100,
    offset: int = 0,
    db: Optional[Session] = None,
) -> list[dict]:
    """
    Query audit logs with optional filters.

    Returns:
        List of audit log records as dictionaries
    """
    close_db = False
    if db is None:
        db = get_db()
        close_db = True

    try:
        query = db.query(AuditLog)

        if invoice_id:
            query = query.filter(AuditLog.invoice_id == invoice_id)
        if stage is not None:
            query = query.filter(AuditLog.stage == stage)
        if send_status:
            query = query.filter(AuditLog.send_status == send_status)
        if date_from:
            query = query.filter(AuditLog.timestamp >= datetime.combine(date_from, datetime.min.time()))
        if date_to:
            query = query.filter(AuditLog.timestamp <= datetime.combine(date_to, datetime.max.time()))

        records = (
            query.order_by(desc(AuditLog.timestamp))
            .offset(offset)
            .limit(limit)
            .all()
        )

        return [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "invoice_id": r.invoice_id,
                "client_name": r.client_name,
                "contact_email": r.contact_email,
                "stage": r.stage,
                "tone": r.tone,
                "send_status": r.send_status,
                "generated_subject": r.generated_subject,
                "generated_body": r.generated_body,
                "delivery_provider": r.delivery_provider,
                "retry_count": r.retry_count,
                "error_message": r.error_message,
                "days_overdue": r.days_overdue,
            }
            for r in records
        ]

    finally:
        if close_db:
            db.close()


def get_audit_log_count(db: Optional[Session] = None) -> int:
    """Get total count of audit log records."""
    close_db = False
    if db is None:
        db = get_db()
        close_db = True
    try:
        return db.query(AuditLog).count()
    finally:
        if close_db:
            db.close()


def get_communication_history(
    invoice_id: str, db: Optional[Session] = None
) -> list[dict]:
    """Get full communication history for a specific invoice."""
    return query_audit_logs(invoice_id=invoice_id, limit=1000, db=db)


def export_audit_logs_csv(
    logs: Optional[list[dict]] = None,
    db: Optional[Session] = None,
) -> str:
    """Export audit logs as CSV string."""
    if logs is None:
        logs = query_audit_logs(limit=10000, db=db)

    if not logs:
        return ""

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=logs[0].keys())
    writer.writeheader()
    writer.writerows(logs)
    return output.getvalue()
