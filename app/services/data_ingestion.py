"""
Data ingestion module.

Supports loading invoice records from:
- CSV files
- Excel (.xlsx) files
- SQLite database queries

Validates each record against the Invoice Pydantic model and separates
valid records from validation errors.
"""

import logging
from pathlib import Path
from typing import Optional

import pandas as pd
from pydantic import ValidationError as PydanticValidationError

from app.models.schemas import Invoice, ValidationError as ValidationErrorModel

logger = logging.getLogger(__name__)


def load_from_csv(file_path: str) -> pd.DataFrame:
    """Load data from a CSV file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {file_path}")
    if not path.suffix.lower() == ".csv":
        raise ValueError(f"Expected .csv file, got: {path.suffix}")

    logger.info(f"Loading CSV data from: {file_path}")
    df = pd.read_csv(file_path, dtype={"invoice_id": str, "follow_up_count": int})
    logger.info(f"Loaded {len(df)} rows from CSV")
    return df


def load_from_excel(file_path: str) -> pd.DataFrame:
    """Load data from an Excel (.xlsx) file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Excel file not found: {file_path}")
    if path.suffix.lower() not in (".xlsx", ".xls"):
        raise ValueError(f"Expected .xlsx/.xls file, got: {path.suffix}")

    logger.info(f"Loading Excel data from: {file_path}")
    df = pd.read_excel(file_path, dtype={"invoice_id": str, "follow_up_count": int})
    logger.info(f"Loaded {len(df)} rows from Excel")
    return df


def load_from_sqlite(db_path: str, table_name: str = "invoices") -> pd.DataFrame:
    """Load data from a SQLite database table."""
    import sqlite3

    path = Path(db_path)
    if not path.exists():
        raise FileNotFoundError(f"Database file not found: {db_path}")

    logger.info(f"Loading data from SQLite: {db_path}, table: {table_name}")
    conn = sqlite3.connect(db_path)
    try:
        df = pd.read_sql(f"SELECT * FROM {table_name}", conn)
        logger.info(f"Loaded {len(df)} rows from SQLite")
        return df
    finally:
        conn.close()


def load_data(source: str, table_name: str = "invoices") -> pd.DataFrame:
    """
    Load data from the specified source.

    Auto-detects the source type based on file extension.
    """
    source = source.strip()
    path = Path(source)
    ext = path.suffix.lower()

    if ext == ".csv":
        return load_from_csv(source)
    elif ext in (".xlsx", ".xls"):
        return load_from_excel(source)
    elif ext in (".db", ".sqlite", ".sqlite3"):
        return load_from_sqlite(source, table_name)
    else:
        raise ValueError(
            f"Unsupported file format: {ext}. "
            "Supported formats: .csv, .xlsx, .xls, .db, .sqlite"
        )


def validate_dataframe(
    df: pd.DataFrame,
) -> tuple[list[Invoice], list[ValidationErrorModel]]:
    """
    Validate each row of a DataFrame against the Invoice model.

    Returns:
        Tuple of (valid_invoices, validation_errors)
    """
    valid_invoices: list[Invoice] = []
    errors: list[ValidationErrorModel] = []
    seen_ids: set[str] = set()

    # Normalize column names (lowercase, strip whitespace)
    df.columns = [col.strip().lower().replace(" ", "_") for col in df.columns]

    # Required columns check
    required_columns = {"invoice_id", "client_name", "amount_due", "due_date", "contact_email"}
    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}. "
            f"Available columns: {list(df.columns)}"
        )

    # Set default for follow_up_count if missing
    if "follow_up_count" not in df.columns:
        df["follow_up_count"] = 0

    for idx, row in df.iterrows():
        row_dict = row.to_dict()

        # Replace NaN values with None
        row_dict = {
            k: (None if pd.isna(v) else v) for k, v in row_dict.items()
        }

        # Check for duplicates
        raw_id = str(row_dict.get("invoice_id", "")).strip()
        if raw_id in seen_ids:
            errors.append(
                ValidationErrorModel(
                    row_index=int(idx),
                    invoice_id=raw_id,
                    field="invoice_id",
                    error=f"Duplicate invoice ID: {raw_id}",
                    raw_data=row_dict,
                )
            )
            logger.warning(f"Row {idx}: Duplicate invoice ID '{raw_id}'")
            continue

        try:
            invoice = Invoice(**row_dict)
            seen_ids.add(invoice.invoice_id)
            valid_invoices.append(invoice)
        except PydanticValidationError as e:
            for error in e.errors():
                field = ".".join(str(loc) for loc in error["loc"])
                errors.append(
                    ValidationErrorModel(
                        row_index=int(idx),
                        invoice_id=raw_id if raw_id else None,
                        field=field,
                        error=error["msg"],
                        raw_data=row_dict,
                    )
                )
            logger.warning(f"Row {idx}: Validation failed — {e.error_count()} errors")

    logger.info(
        f"Validation complete: {len(valid_invoices)} valid, {len(errors)} errors"
    )
    return valid_invoices, errors


def ingest_invoices(
    source: str, table_name: str = "invoices"
) -> tuple[list[Invoice], list[ValidationErrorModel]]:
    """
    Full ingestion pipeline: load data and validate.

    Args:
        source: File path to CSV, Excel, or SQLite database
        table_name: Table name for SQLite sources

    Returns:
        Tuple of (valid_invoices, validation_errors)
    """
    logger.info(f"Starting ingestion from: {source}")
    df = load_data(source, table_name)
    valid, errors = validate_dataframe(df)
    logger.info(
        f"Ingestion complete: {len(valid)} valid invoices, {len(errors)} validation errors"
    )
    return valid, errors
