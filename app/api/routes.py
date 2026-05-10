"""
FastAPI route definitions.

Provides REST API endpoints for:
- Processing invoices (trigger pipeline)
- Querying audit logs
- Viewing escalated accounts
- Dashboard statistics
- Health check
"""

import logging
from datetime import date
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse

from app.models.schemas import ProcessInvoicesRequest, ProcessingResult
from app.agents.email_agent import run_agent
from app.services.audit_logger import query_audit_logs, get_audit_log_count, export_audit_logs_csv
from app.services.escalation_manager import get_open_escalations, resolve_escalation, get_escalation_count
from app.models.database import init_database, get_db
from app.models.database import AuditLog, EscalationRecord
from app.utils.config import get_settings
from sqlalchemy import func

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "finance-followup-agent"}


@router.post("/process-invoices", response_model=ProcessingResult)
def process_invoices(request: ProcessInvoicesRequest):
    """
    Trigger the invoice processing pipeline.

    Processes overdue invoices from the specified source, generates
    personalized follow-up emails, and sends or simulates delivery.
    """
    try:
        settings = get_settings()
        dry_run = request.dry_run if request.dry_run is not None else settings.dry_run

        logger.info(
            f"Processing invoices: source={request.source}, dry_run={dry_run}"
        )

        result = run_agent(source=request.source, dry_run=dry_run)
        return result

    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        raise HTTPException(status_code=500, detail=f"Processing failed: {str(e)}")


@router.get("/audit-logs")
async def get_audit_logs(
    invoice_id: Optional[str] = Query(None),
    stage: Optional[int] = Query(None, ge=1, le=5),
    send_status: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """Query audit logs with optional filters."""
    try:
        logs = query_audit_logs(
            invoice_id=invoice_id,
            stage=stage,
            send_status=send_status,
            date_from=date_from,
            date_to=date_to,
            limit=limit,
            offset=offset,
        )
        total = get_audit_log_count()
        return {"total": total, "count": len(logs), "logs": logs}
    except Exception as e:
        logger.error(f"Failed to query audit logs: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/audit-logs/export")
async def export_audit_logs():
    """Export audit logs as CSV."""
    try:
        csv_content = export_audit_logs_csv()
        if not csv_content:
            return {"message": "No audit logs to export"}

        return StreamingResponse(
            iter([csv_content]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=audit_logs.csv"},
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/escalated")
async def get_escalated():
    """Get all open escalation tickets."""
    try:
        escalations = get_open_escalations()
        return {"count": len(escalations), "escalations": escalations}
    except Exception as e:
        logger.error(f"Failed to get escalations: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/escalated/{invoice_id}/resolve")
async def resolve_escalated(invoice_id: str, notes: str = ""):
    """Resolve an escalated account."""
    try:
        success = resolve_escalation(invoice_id, notes)
        if not success:
            raise HTTPException(
                status_code=404,
                detail=f"No open escalation found for {invoice_id}",
            )
        return {"message": f"Escalation resolved for {invoice_id}"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_stats():
    """Get dashboard statistics."""
    try:
        db = get_db()
        try:
            # Total audit logs
            total_logs = db.query(AuditLog).count()

            # Status counts
            status_counts = (
                db.query(AuditLog.send_status, func.count(AuditLog.id))
                .group_by(AuditLog.send_status)
                .all()
            )
            status_dict = {status: count for status, count in status_counts}

            # Stage distribution
            stage_counts = (
                db.query(AuditLog.stage, func.count(AuditLog.id))
                .group_by(AuditLog.stage)
                .all()
            )
            stage_dict = {f"Stage {stage}": count for stage, count in stage_counts}

            # Escalation count
            esc_count = get_escalation_count(db=db)

            # Today's emails
            today = date.today()
            from datetime import datetime
            today_start = datetime.combine(today, datetime.min.time())
            today_count = (
                db.query(AuditLog)
                .filter(AuditLog.timestamp >= today_start)
                .count()
            )

            return {
                "total_communications": total_logs,
                "today_count": today_count,
                "status_breakdown": status_dict,
                "stage_distribution": stage_dict,
                "open_escalations": esc_count,
                "success_rate": (
                    round(
                        (status_dict.get("SUCCESS", 0) + status_dict.get("SIMULATED", 0))
                        / total_logs * 100, 1
                    ) if total_logs > 0 else 0
                ),
            }
        finally:
            db.close()

    except Exception as e:
        logger.error(f"Failed to get stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))
