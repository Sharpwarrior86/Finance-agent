"""
LangGraph Email Agent — Core workflow orchestrator.

Implements a stateful multi-step workflow pipeline that:
1. Loads and validates invoice data
2. Detects overdue invoices
3. Assigns escalation stages and tones
4. Generates personalized emails via LLM (Google Gemini)
5. Sends or simulates email delivery
6. Writes audit logs
7. Handles escalations
"""

import json
import logging
from datetime import datetime
from typing import TypedDict, Optional, Annotated
import operator

from langgraph.graph import StateGraph, START, END

from app.models.schemas import (
    Invoice,
    OverdueInvoice,
    EmailOutput,
    AuditLogEntry,
    EscalationTicket,
    SendStatus,
    EscalationStage,
    ProcessingResult,
    ValidationError as ValidationErrorModel,
)
from app.models.database import init_database
from app.services.data_ingestion import ingest_invoices
from app.services.overdue_detector import detect_overdue_invoices
from app.services.tone_engine import get_tone_config
from app.services.email_sender import get_email_sender, send_with_retry
from app.services.audit_logger import write_batch_audit_logs
from app.services.escalation_manager import create_escalation_ticket
from app.prompts.system_prompt import get_system_prompt, build_user_prompt
from app.utils.config import get_settings

logger = logging.getLogger(__name__)


# =============================================================================
# Agent State
# =============================================================================


class AgentState(TypedDict):
    """State schema for the LangGraph email agent workflow."""

    # Input
    source: str
    dry_run: bool

    # Pipeline data
    valid_invoices: list[dict]
    validation_errors: list[dict]
    overdue_invoices: list[dict]
    not_overdue_invoices: list[dict]

    # Generated outputs
    generated_emails: list[dict]
    escalated_tickets: list[dict]
    audit_entries: list[dict]

    # Processing stats
    errors: list[str]
    stats: dict


# =============================================================================
# Node Functions
# =============================================================================


def load_and_validate(state: AgentState) -> dict:
    """Node 1: Load data from source and validate records."""
    source = state["source"]
    logger.info(f"[Node: load_and_validate] Loading from: {source}")

    try:
        valid, errors = ingest_invoices(source)

        return {
            "valid_invoices": [inv.model_dump() for inv in valid],
            "validation_errors": [err.model_dump() for err in errors],
            "stats": {
                "total_loaded": len(valid) + len(errors),
                "valid_count": len(valid),
                "validation_error_count": len(errors),
            },
        }
    except Exception as e:
        logger.error(f"Data ingestion failed: {e}")
        return {
            "valid_invoices": [],
            "validation_errors": [],
            "errors": [f"Data ingestion failed: {str(e)}"],
            "stats": {"total_loaded": 0, "valid_count": 0, "validation_error_count": 0},
        }


def detect_overdue(state: AgentState) -> dict:
    """Node 2: Calculate days overdue and assign escalation stages."""
    valid_invoices = [Invoice(**inv) for inv in state["valid_invoices"]]
    logger.info(f"[Node: detect_overdue] Processing {len(valid_invoices)} invoices")

    if not valid_invoices:
        return {
            "overdue_invoices": [],
            "not_overdue_invoices": [],
        }

    overdue, not_overdue = detect_overdue_invoices(valid_invoices)

    return {
        "overdue_invoices": [o.model_dump() for o in overdue],
        "not_overdue_invoices": [inv.model_dump() for inv in not_overdue],
    }


def generate_emails(state: AgentState) -> dict:
    """Node 3: Generate personalized emails via LLM for non-escalated invoices."""
    overdue_data = state["overdue_invoices"]
    dry_run = state.get("dry_run", True)

    # Filter non-escalated invoices
    to_email = [
        OverdueInvoice(**o)
        for o in overdue_data
        if not o.get("is_escalated", False)
    ]

    escalated_data = [
        OverdueInvoice(**o)
        for o in overdue_data
        if o.get("is_escalated", False)
    ]

    logger.info(
        f"[Node: generate_emails] Generating {len(to_email)} emails, "
        f"{len(escalated_data)} escalated"
    )

    generated = []
    errors = state.get("errors", [])

    if to_email:
        try:
            import time
            from langchain_google_genai import ChatGoogleGenerativeAI

            settings = get_settings()
            llm = ChatGoogleGenerativeAI(
                model="gemini-2.0-flash",
                temperature=0.3,
                google_api_key=settings.google_api_key,
                max_output_tokens=1000,
                max_retries=2,
            )

            system_prompt = get_system_prompt()

            for idx, overdue_inv in enumerate(to_email):
                # Rate limit: pause between API calls to stay within free tier limits
                if idx > 0:
                    time.sleep(4)  # ~15 requests/minute for free tier
                try:
                    user_prompt = build_user_prompt(overdue_inv)

                    response = llm.invoke([
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ])

                    # Parse JSON response
                    content = response.content.strip()
                    # Clean up potential markdown code blocks
                    if content.startswith("```"):
                        # Remove ```json or ``` prefix
                        lines = content.split("\n")
                        content = "\n".join(lines[1:])
                        if content.endswith("```"):
                            content = content[:-3]
                        content = content.strip()

                    email_data = json.loads(content)

                    email_output = EmailOutput(
                        subject=email_data.get("subject", "Payment Reminder"),
                        body=email_data.get("body", ""),
                        tone=overdue_inv.tone.value,
                        stage=overdue_inv.stage.value,
                    )

                    generated.append({
                        "overdue_invoice": overdue_inv.model_dump(),
                        "email": email_output.model_dump(),
                    })

                    logger.info(
                        f"Email generated for {overdue_inv.invoice.invoice_id} "
                        f"(Stage {overdue_inv.stage.value})"
                    )

                except json.JSONDecodeError as e:
                    error = f"Failed to parse LLM response for {overdue_inv.invoice.invoice_id}: {e}"
                    logger.error(error)
                    errors.append(error)
                except Exception as e:
                    error = f"Email generation failed for {overdue_inv.invoice.invoice_id}: {e}"
                    logger.error(error)
                    errors.append(error)

        except ImportError:
            error = "langchain-google-genai not installed. Run: pip install langchain-google-genai"
            logger.error(error)
            errors.append(error)
        except Exception as e:
            error = f"LLM initialization failed: {e}"
            logger.error(error)
            errors.append(error)

    # Handle escalations
    escalated_tickets = []
    for esc_inv in escalated_data:
        try:
            ticket = create_escalation_ticket(esc_inv)
            escalated_tickets.append(ticket.model_dump())
        except Exception as e:
            error = f"Escalation failed for {esc_inv.invoice.invoice_id}: {e}"
            logger.error(error)
            errors.append(error)

    return {
        "generated_emails": generated,
        "escalated_tickets": escalated_tickets,
        "errors": errors,
    }


def send_or_simulate(state: AgentState) -> dict:
    """Node 4: Send emails via SMTP/API or simulate in dry-run mode."""
    generated = state.get("generated_emails", [])
    dry_run = state.get("dry_run", True)

    settings = get_settings()
    provider = "dry_run" if dry_run else settings.email_provider
    sender = get_email_sender(provider)

    audit_entries = []
    errors = state.get("errors", [])

    logger.info(
        f"[Node: send_or_simulate] Processing {len(generated)} emails "
        f"(provider: {provider})"
    )

    for item in generated:
        overdue_inv = OverdueInvoice(**item["overdue_invoice"])
        email = EmailOutput(**item["email"])
        invoice = overdue_inv.invoice

        status, error, retries = send_with_retry(
            sender=sender,
            to_email=invoice.contact_email,
            subject=email.subject,
            body=email.body,
        )

        audit_entry = AuditLogEntry(
            timestamp=datetime.utcnow(),
            invoice_id=invoice.invoice_id,
            client_name=invoice.client_name,
            contact_email=invoice.contact_email,
            stage=overdue_inv.stage.value,
            tone=overdue_inv.tone.value,
            send_status=status,
            generated_subject=email.subject,
            generated_body=email.body,
            delivery_provider=provider,
            retry_count=retries,
            error_message=error,
            days_overdue=overdue_inv.days_overdue,
        )
        audit_entries.append(audit_entry.model_dump())

        if status == SendStatus.FAILED:
            errors.append(
                f"Email delivery failed for {invoice.invoice_id}: {error}"
            )

    # Add escalation audit entries
    for ticket_data in state.get("escalated_tickets", []):
        audit_entry = AuditLogEntry(
            timestamp=datetime.utcnow(),
            invoice_id=ticket_data["invoice_id"],
            client_name=ticket_data["client_name"],
            contact_email=ticket_data["contact_email"],
            stage=EscalationStage.ESCALATION.value,
            tone="Escalated - Human Review",
            send_status=SendStatus.ESCALATED,
            generated_subject="",
            generated_body="",
            delivery_provider="none",
            retry_count=0,
            days_overdue=ticket_data["days_overdue"],
        )
        audit_entries.append(audit_entry.model_dump())

    return {
        "audit_entries": audit_entries,
        "errors": errors,
    }


def write_audit_logs(state: AgentState) -> dict:
    """Node 5: Persist audit log entries to the database."""
    entries_data = state.get("audit_entries", [])
    logger.info(f"[Node: write_audit_logs] Writing {len(entries_data)} audit entries")

    if entries_data:
        try:
            entries = []
            for e in entries_data:
                # Convert string status back to enum if needed
                if isinstance(e.get("send_status"), str):
                    e["send_status"] = SendStatus(e["send_status"])
                entries.append(AuditLogEntry(**e))

            write_batch_audit_logs(entries)
        except Exception as e:
            logger.error(f"Failed to write audit logs: {e}")

    # Calculate final stats
    generated = state.get("generated_emails", [])
    escalated = state.get("escalated_tickets", [])
    errors = state.get("errors", [])
    prev_stats = state.get("stats", {})

    success_count = sum(
        1 for a in entries_data
        if a.get("send_status") in ("SUCCESS", "SIMULATED", SendStatus.SUCCESS, SendStatus.SIMULATED)
    )
    failed_count = sum(
        1 for a in entries_data
        if a.get("send_status") in ("FAILED", SendStatus.FAILED)
    )

    stats = {
        **prev_stats,
        "processed": prev_stats.get("valid_count", 0),
        "emails_generated": len(generated),
        "emails_sent_or_simulated": success_count,
        "escalated": len(escalated),
        "failed": failed_count,
        "total_errors": len(errors),
    }

    return {"stats": stats}


# =============================================================================
# Build the LangGraph Workflow
# =============================================================================


def build_agent_graph() -> StateGraph:
    """Build and compile the LangGraph email agent workflow."""

    workflow = StateGraph(AgentState)

    # Add nodes
    workflow.add_node("load_and_validate", load_and_validate)
    workflow.add_node("detect_overdue", detect_overdue)
    workflow.add_node("generate_emails", generate_emails)
    workflow.add_node("send_or_simulate", send_or_simulate)
    workflow.add_node("write_audit_logs", write_audit_logs)

    # Add edges (sequential pipeline)
    workflow.add_edge(START, "load_and_validate")
    workflow.add_edge("load_and_validate", "detect_overdue")
    workflow.add_edge("detect_overdue", "generate_emails")
    workflow.add_edge("generate_emails", "send_or_simulate")
    workflow.add_edge("send_or_simulate", "write_audit_logs")
    workflow.add_edge("write_audit_logs", END)

    return workflow


def get_compiled_agent():
    """Get the compiled LangGraph agent ready for execution."""
    workflow = build_agent_graph()
    return workflow.compile()


def run_agent(source: str, dry_run: bool = True) -> ProcessingResult:
    """
    Run the full email agent pipeline.

    Args:
        source: Path to the data source file
        dry_run: Whether to simulate email sending

    Returns:
        ProcessingResult with pipeline statistics
    """
    # Initialize database
    init_database()

    # Build and compile the agent
    agent = get_compiled_agent()

    # Initial state
    initial_state: AgentState = {
        "source": source,
        "dry_run": dry_run,
        "valid_invoices": [],
        "validation_errors": [],
        "overdue_invoices": [],
        "not_overdue_invoices": [],
        "generated_emails": [],
        "escalated_tickets": [],
        "audit_entries": [],
        "errors": [],
        "stats": {},
    }

    logger.info(f"Starting agent pipeline: source={source}, dry_run={dry_run}")

    # Run the agent
    final_state = agent.invoke(initial_state)

    # Build result
    stats = final_state.get("stats", {})
    result = ProcessingResult(
        processed=stats.get("processed", 0),
        emails_generated=stats.get("emails_generated", 0),
        escalated=stats.get("escalated", 0),
        failed=stats.get("failed", 0),
        validation_errors=stats.get("validation_error_count", 0),
        details=[
            {
                "email": item["email"],
                "invoice_id": item["overdue_invoice"]["invoice"]["invoice_id"],
            }
            for item in final_state.get("generated_emails", [])
        ],
    )

    logger.info(
        f"Pipeline complete: {result.processed} processed, "
        f"{result.emails_generated} emails, "
        f"{result.escalated} escalated, "
        f"{result.failed} failed"
    )

    return result
