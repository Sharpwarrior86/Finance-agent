"""
SQLAlchemy database models and session management.

Defines the persistence layer for audit logs, escalation records,
and database connection management.
"""

from datetime import datetime, date
from pathlib import Path

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Float,
    Text,
    DateTime,
    Date,
    Boolean,
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session

from app.utils.config import get_settings, get_data_dir

Base = declarative_base()


# =============================================================================
# ORM Models
# =============================================================================


class InvoiceRecord(Base):
    """Persisted invoice record."""

    __tablename__ = "invoices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_id = Column(String(100), unique=True, nullable=False, index=True)
    client_name = Column(String(255), nullable=False)
    amount_due = Column(Float, nullable=False)
    due_date = Column(Date, nullable=False)
    contact_email = Column(String(255), nullable=False)
    follow_up_count = Column(Integer, default=0)
    payment_link = Column(String(500), nullable=True)
    account_manager = Column(String(255), nullable=True)
    status = Column(String(50), default="ACTIVE")  # ACTIVE, ESCALATED, PAID
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AuditLog(Base):
    """Immutable audit log record for every generated communication."""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    invoice_id = Column(String(100), nullable=False, index=True)
    client_name = Column(String(255), nullable=False)
    contact_email = Column(String(255), nullable=False)
    stage = Column(Integer, nullable=False)
    tone = Column(String(100), nullable=False)
    send_status = Column(String(50), nullable=False, index=True)
    generated_subject = Column(Text, default="")
    generated_body = Column(Text, default="")
    delivery_provider = Column(String(50), default="")
    retry_count = Column(Integer, default=0)
    error_message = Column(Text, default="")
    days_overdue = Column(Integer, default=0)


class EscalationRecord(Base):
    """Escalation queue record for accounts requiring human review."""

    __tablename__ = "escalations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    invoice_id = Column(String(100), nullable=False, index=True)
    client_name = Column(String(255), nullable=False)
    contact_email = Column(String(255), nullable=False)
    amount_due = Column(Float, nullable=False)
    due_date = Column(Date, nullable=False)
    days_overdue = Column(Integer, nullable=False)
    follow_up_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    status = Column(String(50), default="OPEN")  # OPEN, IN_REVIEW, RESOLVED
    notes = Column(Text, default="")
    resolved_at = Column(DateTime, nullable=True)


# =============================================================================
# Database Engine & Session Management
# =============================================================================

_engine = None
_SessionLocal = None


def get_engine():
    """Get or create the SQLAlchemy engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        db_url = settings.database_url

        # Ensure data directory exists for SQLite
        if db_url.startswith("sqlite"):
            get_data_dir()

        _engine = create_engine(
            db_url,
            echo=False,
            connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
        )
    return _engine


def get_session_factory():
    """Get or create the session factory."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=get_engine(),
        )
    return _SessionLocal


def get_db() -> Session:
    """Get a database session. Use as context manager or dependency."""
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.close()
        raise


def init_database():
    """Create all tables if they don't exist."""
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


def reset_database():
    """Drop and recreate all tables. USE WITH CAUTION."""
    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
