"""
LLM prompt templates for email generation.

Contains the system prompt, user prompt template, and output format
specifications used by the email generation agent.
"""

from app.models.schemas import EscalationStage, OverdueInvoice
from app.services.tone_engine import get_prompt_fragment, get_subject_prefix
from app.utils.sanitizer import sanitize_string, sanitize_amount


SYSTEM_PROMPT = """You are a professional finance collections assistant for Accounts Receivable.

Generate payment reminder emails for overdue invoices.

## STRICT RULES:
1. Use ONLY provided data. Never fabricate invoice details.
2. Maintain the specified tone level precisely.
3. Include ALL mandatory fields: Client name, Invoice number, Amount due, Due date, Days overdue, Payment link/contact.
4. Keep emails concise (4-8 sentences).
5. Include a clear call-to-action.
6. Never use threatening/aggressive language. Stage 4 may mention escalation to recovery team only.
7. Sign off as Finance Team unless account manager specified.

## OUTPUT FORMAT:
Respond with valid JSON only:
{"subject": "Email subject line", "body": "Full email body"}

No text outside JSON. No markdown code blocks. Raw JSON only."""


USER_PROMPT_TEMPLATE = """Generate a payment reminder email:

Invoice Details:
- Client Name: {client_name}
- Invoice Number: {invoice_id}
- Amount Due: {amount_due}
- Due Date: {due_date}
- Days Overdue: {days_overdue}
- Previous Follow-ups: {follow_up_count}
{payment_link_section}
{account_manager_section}

Tone: {tone_instruction}
Subject Prefix: "{subject_prefix}"

Generate the JSON email now."""


def build_user_prompt(overdue_invoice: OverdueInvoice) -> str:
    """Build the user prompt with sanitized invoice data."""
    invoice = overdue_invoice.invoice

    payment_link_section = ""
    if invoice.payment_link:
        payment_link_section = f"- Payment Link: {sanitize_string(invoice.payment_link)}"
    else:
        payment_link_section = "- Payment Link: Not available — ask client to contact finance team."

    account_manager_section = ""
    if invoice.account_manager:
        account_manager_section = (
            f"- Account Manager: {sanitize_string(invoice.account_manager)}\n"
            f"Sign off using the account manager's name."
        )

    return USER_PROMPT_TEMPLATE.format(
        client_name=sanitize_string(invoice.client_name),
        invoice_id=sanitize_string(invoice.invoice_id),
        amount_due=sanitize_amount(invoice.amount_due),
        due_date=invoice.due_date.strftime("%d %B %Y"),
        days_overdue=overdue_invoice.days_overdue,
        follow_up_count=invoice.follow_up_count,
        payment_link_section=payment_link_section,
        account_manager_section=account_manager_section,
        tone_instruction=get_prompt_fragment(overdue_invoice.stage),
        subject_prefix=get_subject_prefix(overdue_invoice.stage),
    )


def get_system_prompt() -> str:
    """Get the system prompt for the LLM."""
    return SYSTEM_PROMPT
