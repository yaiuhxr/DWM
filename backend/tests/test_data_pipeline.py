"""Tests for CSV/XLSX data validation, cleaning, duplicate detection, and security guards."""
from __future__ import annotations

from io import BytesIO

import pandas as pd
import pytest

from app.core.exceptions import ValidationAppError
from app.services.data_pipeline import map_and_clean_dataframe
from app.utils.file_security import validate_data_upload
from app.utils.formatting import sanitize_csv_cell


def test_cleaning_duplicates_invalid_and_financials():
    raw = pd.DataFrame(
        [
            # Valid row
            {"cust_id": "C1", "order_id": "O1", "sku": "S1", "brand": "Nike", "category": "Oversized", "qty": 2, "price": 1000, "discount": 0.10, "cost": 500, "date": "2026-01-05", "status": "delivered", "returned_qty": 0},
            # Exact duplicate of row 1
            {"cust_id": "C1", "order_id": "O1", "sku": "S1", "brand": "Nike", "category": "Oversized", "qty": 2, "price": 1000, "discount": 0.10, "cost": 500, "date": "2026-01-05", "status": "delivered", "returned_qty": 0},
            # Invalid negative qty
            {"cust_id": "C2", "order_id": "O2", "sku": "S2", "brand": "Puma", "category": "Polo", "qty": -1, "price": 1200, "discount": 0, "cost": 600, "date": "2026-01-06", "status": "completed", "returned_qty": 0},
            # Invalid date
            {"cust_id": "C3", "order_id": "O3", "sku": "S3", "brand": "Adidas", "category": "Plain", "qty": 1, "price": 900, "discount": 0, "cost": None, "date": "not-a-date", "status": "completed", "returned_qty": 0},
            # Valid cancelled order => 0 net revenue & profit
            {"cust_id": "C4", "order_id": "O4", "sku": "S4", "brand": "Zara", "category": "Graphic", "qty": 3, "price": 1500, "discount": 0, "cost": 700, "date": "2026-01-07", "status": "Cancelled", "returned_qty": 0},
            # Valid row with missing unit_cost (should be imputed from row 1 ratio = 0.5)
            {"cust_id": "C5", "order_id": "O5", "sku": "S5", "brand": "HRX", "category": "Slim Fit", "qty": 2, "price": 800, "discount": 0.0, "cost": None, "date": "2026-01-08", "status": "Completed", "returned_qty": 1},
        ]
    )

    clean, qr = map_and_clean_dataframe(raw)
    assert qr["raw_row_count"] == 6
    assert qr["invalid_row_count"] == 2
    assert qr["duplicate_count"] == 1
    assert qr["valid_row_count"] == 3
    assert qr["imputed_values"]["unit_cost"] == 1

    # Row 1: 2 * 1000 * (1 - 0.10) = 1800, cost 1000, profit 800
    r1 = clean[clean["order_id"] == "O1"].iloc[0]
    assert r1["net_revenue"] == 1800.0
    assert r1["profit"] == 800.0
    assert r1["order_status"] == "Completed"

    # Cancelled row => 0
    r4 = clean[clean["order_id"] == "O4"].iloc[0]
    assert r4["net_revenue"] == 0.0
    assert r4["profit"] == 0.0

    # Partially returned row: kept 1 of 2 @ 800, imputed cost 400 => rev 800, profit 400
    r5 = clean[clean["order_id"] == "O5"].iloc[0]
    assert r5["order_status"] == "Partially Returned"
    assert r5["net_quantity"] == 1
    assert r5["net_revenue"] == 800.0
    assert r5["profit"] == 400.0


def test_missing_required_column_raises():
    df = pd.DataFrame([{"foo": 1, "bar": 2}])
    with pytest.raises(ValidationAppError):
        map_and_clean_dataframe(df)


def test_file_security_and_csv_formula_sanitization():
    with pytest.raises(ValidationAppError):
        validate_data_upload("evil.exe", b"MZ\x90\x00")
    with pytest.raises(ValidationAppError):
        validate_data_upload("fake.xlsx", b"not-a-zip")
    with pytest.raises(ValidationAppError):
        validate_data_upload("empty.csv", b"")

    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'")
    assert sanitize_csv_cell("+1+1").startswith("'")
    assert sanitize_csv_cell("Nike Tee") == "Nike Tee"
