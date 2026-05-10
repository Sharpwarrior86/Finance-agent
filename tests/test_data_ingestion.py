"""
Unit tests for data ingestion module.
"""

import pytest
import tempfile
import os
from pathlib import Path

import pandas as pd

from app.services.data_ingestion import (
    load_from_csv,
    validate_dataframe,
    ingest_invoices,
)


@pytest.fixture
def valid_csv(tmp_path):
    """Create a valid CSV file for testing."""
    csv_content = """invoice_id,client_name,amount_due,due_date,contact_email,follow_up_count,payment_link
INV-001,Test Client A,5000.00,2025-04-20,testa@example.com,0,https://pay.example.com/001
INV-002,Test Client B,12000.50,2025-04-15,testb@example.com,1,
INV-003,Test Client C,8500.00,2025-04-25,testc@example.com,2,https://pay.example.com/003
"""
    csv_path = tmp_path / "valid_invoices.csv"
    csv_path.write_text(csv_content)
    return str(csv_path)


@pytest.fixture
def invalid_csv(tmp_path):
    """Create a CSV with validation errors."""
    csv_content = """invoice_id,client_name,amount_due,due_date,contact_email,follow_up_count
INV-001,Valid Client,5000.00,2025-04-20,valid@example.com,0
INV-002,Bad Email,3000.00,2025-04-15,not-an-email,1
INV-003,Negative Amount,-1000.00,2025-04-25,neg@example.com,0
INV-001,Duplicate ID,2000.00,2025-04-22,dup@example.com,0
"""
    csv_path = tmp_path / "invalid_invoices.csv"
    csv_path.write_text(csv_content)
    return str(csv_path)


@pytest.fixture
def missing_columns_csv(tmp_path):
    """Create a CSV with missing required columns."""
    csv_content = """invoice_id,client_name,amount_due
INV-001,Test,5000.00
"""
    csv_path = tmp_path / "missing_columns.csv"
    csv_path.write_text(csv_content)
    return str(csv_path)


class TestLoadFromCSV:
    """Tests for CSV loading."""

    def test_loads_valid_csv(self, valid_csv):
        df = load_from_csv(valid_csv)
        assert len(df) == 3
        assert "invoice_id" in df.columns

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            load_from_csv("/nonexistent/file.csv")

    def test_wrong_extension(self, tmp_path):
        txt_path = tmp_path / "data.txt"
        txt_path.write_text("test")
        with pytest.raises(ValueError, match="Expected .csv"):
            load_from_csv(str(txt_path))


class TestValidateDataframe:
    """Tests for DataFrame validation."""

    def test_valid_data(self, valid_csv):
        df = load_from_csv(valid_csv)
        valid, errors = validate_dataframe(df)
        assert len(valid) == 3
        assert len(errors) == 0

    def test_invalid_email_rejected(self, invalid_csv):
        df = load_from_csv(invalid_csv)
        valid, errors = validate_dataframe(df)
        # INV-002 has bad email, INV-003 has negative amount, INV-001 dup
        assert len(valid) == 1  # Only the first valid one
        assert len(errors) >= 2  # At least bad email + negative amount

    def test_duplicate_detection(self, invalid_csv):
        df = load_from_csv(invalid_csv)
        valid, errors = validate_dataframe(df)
        dup_errors = [e for e in errors if "Duplicate" in e.error]
        assert len(dup_errors) >= 1

    def test_missing_columns_raises(self, missing_columns_csv):
        df = load_from_csv(missing_columns_csv)
        with pytest.raises(ValueError, match="Missing required columns"):
            validate_dataframe(df)

    def test_negative_amount_rejected(self, invalid_csv):
        df = load_from_csv(invalid_csv)
        valid, errors = validate_dataframe(df)
        neg_errors = [e for e in errors if e.invoice_id == "INV-003"]
        assert len(neg_errors) >= 1


class TestIngestInvoices:
    """Tests for the full ingestion pipeline."""

    def test_full_pipeline(self, valid_csv):
        valid, errors = ingest_invoices(valid_csv)
        assert len(valid) == 3
        assert len(errors) == 0

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            ingest_invoices("/nonexistent/file.csv")

    def test_unsupported_format(self, tmp_path):
        path = tmp_path / "data.json"
        path.write_text("{}")
        with pytest.raises(ValueError, match="Unsupported file format"):
            ingest_invoices(str(path))
