"""
Email delivery module.

Supports multiple delivery methods:
- SMTP (smtplib with TLS)
- SendGrid API
- Dry-run (simulation mode for testing)

Includes retry logic with exponential backoff.
"""

import json
import logging
import smtplib
import time
from abc import ABC, abstractmethod
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path

from app.models.schemas import SendStatus
from app.utils.config import get_settings, get_logs_dir

logger = logging.getLogger(__name__)


class BaseEmailSender(ABC):
    """Abstract base class for email senders."""

    @abstractmethod
    def send(
        self,
        to_email: str,
        subject: str,
        body: str,
        from_email: str = "",
        from_name: str = "",
    ) -> tuple[SendStatus, str]:
        """
        Send an email.

        Returns:
            Tuple of (status, error_message)
        """
        pass


class DryRunSender(BaseEmailSender):
    """Simulates email sending — logs content without sending."""

    def __init__(self):
        self.logs_dir = get_logs_dir()
        self.sent_emails: list[dict] = []

    def send(
        self,
        to_email: str,
        subject: str,
        body: str,
        from_email: str = "",
        from_name: str = "",
    ) -> tuple[SendStatus, str]:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "to": to_email,
            "from": f"{from_name} <{from_email}>",
            "subject": subject,
            "body": body,
            "status": "SIMULATED",
        }
        self.sent_emails.append(log_entry)

        # Write to log file
        log_file = self.logs_dir / "dry_run_emails.json"
        try:
            existing = []
            if log_file.exists():
                with open(log_file, "r") as f:
                    existing = json.load(f)
            existing.append(log_entry)
            with open(log_file, "w") as f:
                json.dump(existing, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to write dry-run log: {e}")

        logger.info(
            f"[DRY RUN] Email simulated → To: {to_email} | Subject: {subject}"
        )
        return SendStatus.SIMULATED, ""


class SMTPSender(BaseEmailSender):
    """Sends emails via SMTP with TLS."""

    def __init__(self):
        settings = get_settings()
        self.host = settings.smtp_host
        self.port = settings.smtp_port
        self.user = settings.smtp_user
        self.password = settings.smtp_password

    def send(
        self,
        to_email: str,
        subject: str,
        body: str,
        from_email: str = "",
        from_name: str = "",
    ) -> tuple[SendStatus, str]:
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"{from_name} <{from_email}>" if from_name else from_email
            msg["To"] = to_email

            # Plain text body
            msg.attach(MIMEText(body, "plain", "utf-8"))

            with smtplib.SMTP(self.host, self.port, timeout=30) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(self.user, self.password)
                server.sendmail(from_email, [to_email], msg.as_string())

            logger.info(f"[SMTP] Email sent → To: {to_email} | Subject: {subject}")
            return SendStatus.SUCCESS, ""

        except smtplib.SMTPAuthenticationError as e:
            error = f"SMTP authentication failed: {e}"
            logger.error(error)
            return SendStatus.FAILED, error
        except smtplib.SMTPException as e:
            error = f"SMTP error: {e}"
            logger.error(error)
            return SendStatus.FAILED, error
        except Exception as e:
            error = f"Email send failed: {e}"
            logger.error(error)
            return SendStatus.FAILED, error


class SendGridSender(BaseEmailSender):
    """Sends emails via SendGrid API."""

    def __init__(self):
        settings = get_settings()
        self.api_key = settings.sendgrid_api_key

    def send(
        self,
        to_email: str,
        subject: str,
        body: str,
        from_email: str = "",
        from_name: str = "",
    ) -> tuple[SendStatus, str]:
        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Mail, Email, To, Content

            message = Mail(
                from_email=Email(from_email, from_name),
                to_emails=To(to_email),
                subject=subject,
                plain_text_content=Content("text/plain", body),
            )

            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)

            if response.status_code in (200, 201, 202):
                logger.info(f"[SendGrid] Email sent → To: {to_email}")
                return SendStatus.SUCCESS, ""
            else:
                error = f"SendGrid returned status {response.status_code}"
                logger.error(error)
                return SendStatus.FAILED, error

        except ImportError:
            error = "SendGrid package not installed. Run: pip install sendgrid"
            logger.error(error)
            return SendStatus.FAILED, error
        except Exception as e:
            error = f"SendGrid error: {e}"
            logger.error(error)
            return SendStatus.FAILED, error


def get_email_sender(provider: str = "") -> BaseEmailSender:
    """
    Factory function to get the appropriate email sender.

    Args:
        provider: Email provider name ('smtp', 'sendgrid', 'dry_run')

    Returns:
        An instance of BaseEmailSender
    """
    if not provider:
        settings = get_settings()
        provider = settings.email_provider

    provider = provider.lower().strip()

    if provider == "smtp":
        return SMTPSender()
    elif provider == "sendgrid":
        return SendGridSender()
    else:
        return DryRunSender()


def send_with_retry(
    sender: BaseEmailSender,
    to_email: str,
    subject: str,
    body: str,
    from_email: str = "",
    from_name: str = "",
    max_retries: int = 3,
) -> tuple[SendStatus, str, int]:
    """
    Send an email with retry logic (exponential backoff).

    Returns:
        Tuple of (status, error_message, retry_count)
    """
    if not from_email:
        settings = get_settings()
        from_email = settings.sender_email
        from_name = from_name or settings.sender_name

    for attempt in range(max_retries):
        status, error = sender.send(to_email, subject, body, from_email, from_name)

        if status in (SendStatus.SUCCESS, SendStatus.SIMULATED):
            return status, "", attempt

        if attempt < max_retries - 1:
            wait_time = 2 ** attempt  # 1s, 2s, 4s
            logger.warning(
                f"Email send failed (attempt {attempt + 1}/{max_retries}). "
                f"Retrying in {wait_time}s..."
            )
            time.sleep(wait_time)

    return SendStatus.FAILED, error, max_retries
