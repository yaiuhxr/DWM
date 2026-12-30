"""CSV/XLSX ingestion, column normalization, validation, cleaning, preview, and chunked import."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.core.cache import analytics_cache, dataframe_cache
from app.core.exceptions import ValidationAppError
from app.core.logging import get_logger
from app.db.models import Dataset, SalesRecord

logger = get_logger("retailiq.pipeline")

# Flexible alias mapping so user-uploaded CSV/XLSX headers match effortlessly
COLUMN_ALIASES: Dict[str, List[str]] = {
    "customer_id": ["customer_id", "cust_id", "customerid", "buyer_id", "user_id"],
    "customer_age": ["customer_age", "age", "buyer_age"],
    "city": ["city", "customer_city", "town"],
    "state": ["state", "region", "province", "customer_state"],
    "order_id": ["order_id", "orderid", "invoice_id", "txn_id", "transaction_id"],
    "product_id": ["product_id", "sku", "sku_id", "productid", "item_id"],
    "product_name": ["product_name", "item_name", "title", "product_title"],
    "brand_name": ["brand_name", "brand", "manufacturer"],
    "tshirt_category": ["tshirt_category", "category", "t_shirt_category", "style", "fit", "product_category"],
    "colour": ["colour", "color", "shade"],
    "size": ["size", "garment_size"],
    "quantity": ["quantity", "qty", "quantity_purchased", "units", "units_sold"],
    "unit_price": ["unit_price", "price", "mrp", "selling_price", "item_price"],
    "discount_pct": ["discount_pct", "discount", "discount_percent", "discount_percentage", "disc_pct"],
    "unit_cost": ["unit_cost", "cost", "cost_price", "cogs_per_unit"],
    "order_date": ["order_date", "date", "purchase_date", "sale_date", "transaction_date"],
    "order_status": ["order_status", "status", "delivery_status"],
    "payment_method": ["payment_method", "payment", "payment_mode", "pay_method"],
    "ecommerce_platform": ["ecommerce_platform", "platform", "channel", "marketplace", "source"],
    "customer_rating": ["customer_rating", "rating", "review_rating", "stars"],
    "returned_quantity": ["returned_quantity", "returned_qty", "returns", "qty_returned"],
}

REQUIRED_COLUMNS = [
    "customer_id",
    "order_id",
    "product_id",
    "brand_name",
    "tshirt_category",
    "quantity",
    "unit_price",
    "order_date",
]

VALID_STATUS_MAP = {
    "completed": "Completed",
    "delivered": "Completed",
    "complete": "Completed",
    "shipped": "Completed",
    "paid": "Completed",
    "cancelled": "Cancelled",
    "canceled": "Cancelled",
    "returned": "Returned",
    "refunded": "Returned",
    "partially returned": "Partially Returned",
    "partial return": "Partially Returned",
    "pending": "Pending",
    "processing": "Pending",
}

CANONICAL_COLUMNS = [
    "customer_id",
    "customer_age",
    "city",
    "state",
    "order_id",
    "product_id",
    "product_name",
    "brand_name",
    "tshirt_category",
    "colour",
    "size",
    "quantity",
    "unit_price",
    "discount_pct",
    "unit_cost",
    "order_date",
    "order_status",
    "payment_method",
    "ecommerce_platform",
    "customer_rating",
    "returned_quantity",
    "net_quantity",
    "gross_sales",
    "discount_amount",
    "net_revenue",
    "total_cost",
    "profit",
]


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _normalize_header(col: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", str(col).strip().lower()).strip("_")
    return s


def read_tabular_bytes(content: bytes, ext: str) -> pd.DataFrame:
    """Safely read CSV or XLSX bytes into a raw DataFrame."""
    try:
        if ext == ".csv":
            for enc in ("utf-8-sig", "utf-8", "latin-1"):
                try:
                    return pd.read_csv(BytesIO(content), encoding=enc, low_memory=False)
                except UnicodeDecodeError:
                    continue
            raise ValidationAppError("Unable to decode CSV encoding. Please save as UTF-8.")
        if ext == ".xlsx":
            return pd.read_excel(BytesIO(content), engine="openpyxl")
    except ValidationAppError:
        raise
    except Exception as exc:
        raise ValidationAppError(f"Could not parse uploaded file: {str(exc)[:180]}")
    raise ValidationAppError("Unsupported file extension.")


def map_and_clean_dataframe(raw_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Normalize schema, detect duplicates & invalid records, impute optional nulls, compute financials."""
    if raw_df is None or raw_df.empty:
        raise ValidationAppError("The uploaded file contains no rows.")

    original_columns = list(raw_df.columns)
    norm_to_orig = {_normalize_header(c): c for c in original_columns}
    rename_map: Dict[Any, str] = {}
    matched_fields: Dict[str, str] = {}

    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in norm_to_orig and norm_to_orig[alias] not in rename_map:
                orig = norm_to_orig[alias]
                rename_map[orig] = canonical
                matched_fields[canonical] = str(orig)
                break

    df = raw_df.rename(columns=rename_map).copy()
    raw_row_count = int(len(df))

    missing_required = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_required:
        raise ValidationAppError(
            f"Missing required column(s): {', '.join(missing_required)}.",
            details={
                "missing_columns": missing_required,
                "detected_columns": [str(c) for c in original_columns[:40]],
                "hint": "Download the sample CSV template to inspect the expected column headers.",
            },
        )

    # Track missing values before cleaning
    missing_before: Dict[str, int] = {}
    for col in df.columns:
        if col in COLUMN_ALIASES:
            n_miss = int(df[col].isna().sum())
            if n_miss > 0:
                missing_before[col] = n_miss

    # Strip whitespace in key string fields
    for col in ("customer_id", "order_id", "product_id", "product_name", "brand_name", "tshirt_category", "city", "state", "colour", "size", "order_status", "payment_method", "ecommerce_platform"):
        if col in df.columns:
            df[col] = df[col].astype("string").str.strip()
            df[col] = df[col].replace({"": pd.NA, "nan": pd.NA, "None": pd.NA, "null": pd.NA, "NULL": pd.NA})

    # Add optional missing columns with sensible defaults
    defaults = {
        "city": "Unknown",
        "state": "Unknown",
        "product_name": "",
        "colour": "Unknown",
        "size": "M",
        "discount_pct": 0.0,
        "order_status": "Completed",
        "payment_method": "UPI",
        "ecommerce_platform": "Online Store",
        "returned_quantity": 0,
    }
    imputed_counts: Dict[str, int] = {}
    for col, default_val in defaults.items():
        if col not in df.columns:
            df[col] = default_val
        else:
            null_n = int(df[col].isna().sum())
            if null_n > 0:
                df[col] = df[col].fillna(default_val)
                imputed_counts[col] = null_n

    # Parse numeric columns safely
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")
    df["discount_pct"] = pd.to_numeric(df["discount_pct"], errors="coerce").fillna(0.0)
    if "unit_cost" in df.columns:
        df["unit_cost"] = pd.to_numeric(df["unit_cost"], errors="coerce")
    else:
        df["unit_cost"] = np.nan
    df["returned_quantity"] = pd.to_numeric(df["returned_quantity"], errors="coerce").fillna(0)
    if "customer_age" in df.columns:
        df["customer_age"] = pd.to_numeric(df["customer_age"], errors="coerce")
    else:
        df["customer_age"] = np.nan
    if "customer_rating" in df.columns:
        df["customer_rating"] = pd.to_numeric(df["customer_rating"], errors="coerce")
    else:
        df["customer_rating"] = np.nan

    # Handle discount values accidentally passed as fractions (e.g. 0.15 instead of 15%)
    non_zero_disc = df["discount_pct"].dropna()
    if len(non_zero_disc) > 0 and non_zero_disc.max() <= 1.0 and non_zero_disc.min() >= 0.0 and (non_zero_disc > 0).any():
        df["discount_pct"] = (df["discount_pct"] * 100.0).round(2)

    # Parse dates robustly
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce", format="mixed")

    # Normalize status labels
    status_norm = df["order_status"].astype("string").str.lower().str.strip()
    df["order_status"] = status_norm.map(VALID_STATUS_MAP).fillna("Completed")

    # Build invalid record reasons
    invalid_reasons: Dict[str, int] = {}
    req_str_missing = (
        df["customer_id"].isna()
        | df["order_id"].isna()
        | df["product_id"].isna()
        | df["brand_name"].isna()
        | df["tshirt_category"].isna()
    )
    bad_date = df["order_date"].isna()
    bad_qty = df["quantity"].isna() | (df["quantity"] <= 0)
    bad_price = df["unit_price"].isna() | (df["unit_price"] <= 0)

    if int(req_str_missing.sum()):
        invalid_reasons["missing_required_identifier"] = int(req_str_missing.sum())
    if int(bad_date.sum()):
        invalid_reasons["invalid_order_date"] = int(bad_date.sum())
    if int(bad_qty.sum()):
        invalid_reasons["non_positive_or_invalid_quantity"] = int(bad_qty.sum())
    if int(bad_price.sum()):
        invalid_reasons["non_positive_or_invalid_price"] = int(bad_price.sum())

    invalid_mask = req_str_missing | bad_date | bad_qty | bad_price
    invalid_row_count = int(invalid_mask.sum())
    df = df.loc[~invalid_mask].copy()

    # Handle missing unit_cost by imputing median cost ratio (55%) transparently
    cost_missing_mask = df["unit_cost"].isna() | (df["unit_cost"] < 0)
    if int(cost_missing_mask.sum()) > 0:
        valid_ratios = (df.loc[~cost_missing_mask, "unit_cost"] / df.loc[~cost_missing_mask, "unit_price"]).clip(0.1, 0.95)
        median_ratio = float(valid_ratios.median()) if len(valid_ratios) > 0 else 0.55
        imputed_counts["unit_cost"] = int(cost_missing_mask.sum())
        df.loc[cost_missing_mask, "unit_cost"] = (df.loc[cost_missing_mask, "unit_price"] * median_ratio).round(2)

    # Clamp numeric bounds cleanly
    df["quantity"] = df["quantity"].round().astype(int).clip(1, 500)
    df["discount_pct"] = df["discount_pct"].clip(0.0, 95.0).round(2)
    df["returned_quantity"] = df["returned_quantity"].round().astype(int)
    df["returned_quantity"] = np.minimum(np.maximum(0, df["returned_quantity"]), df["quantity"])
    df["unit_price"] = df["unit_price"].round(2)
    df["unit_cost"] = df["unit_cost"].round(2)

    # Validate optional age & rating ranges (set out-of-range to null, do not drop valid sale!)
    age_invalid = df["customer_age"].notna() & ((df["customer_age"] < 12) | (df["customer_age"] > 100))
    if int(age_invalid.sum()):
        df.loc[age_invalid, "customer_age"] = np.nan
    rating_invalid = df["customer_rating"].notna() & ((df["customer_rating"] < 1.0) | (df["customer_rating"] > 5.0))
    if int(rating_invalid.sum()):
        df.loc[rating_invalid, "customer_rating"] = np.nan

    # Normalize product_name if blank
    empty_pname = df["product_name"].astype("string").str.strip().eq("") | df["product_name"].isna()
    if int(empty_pname.sum()) > 0:
        df.loc[empty_pname, "product_name"] = (
            df.loc[empty_pname, "brand_name"].astype(str)
            + " "
            + df.loc[empty_pname, "tshirt_category"].astype(str)
            + " Tee"
        )

    # Normalize sizes to uppercase
    df["size"] = df["size"].astype(str).str.upper().str.strip()
    df["brand_name"] = df["brand_name"].astype(str).str.strip()
    df["tshirt_category"] = df["tshirt_category"].astype(str).str.strip()
    df["colour"] = df["colour"].astype(str).str.strip().str.title()
    df["city"] = df["city"].astype(str).str.strip().str.title()
    df["state"] = df["state"].astype(str).str.strip().str.title()
    df["payment_method"] = df["payment_method"].astype(str).str.strip()
    df["ecommerce_platform"] = df["ecommerce_platform"].astype(str).str.strip()

    # Exact duplicate detection across business line-item identity
    dedup_subset = ["order_id", "customer_id", "product_id", "size", "colour", "order_date", "quantity", "unit_price"]
    before_dedup = len(df)
    df = df.drop_duplicates(subset=dedup_subset, keep="first").copy()
    duplicate_count = int(before_dedup - len(df))

    # Reconcile Returned / Partially Returned consistency
    fully_returned = df["returned_quantity"] >= df["quantity"]
    df.loc[fully_returned & (df["order_status"] == "Completed"), "order_status"] = "Returned"
    part_returned = (df["returned_quantity"] > 0) & (df["returned_quantity"] < df["quantity"])
    df.loc[part_returned & (df["order_status"] == "Completed"), "order_status"] = "Partially Returned"

    # Canonical financial calculations (Cancelled => 0 realized revenue/cost/profit)
    is_cancelled = df["order_status"] == "Cancelled"
    df["net_quantity"] = np.where(is_cancelled, 0, df["quantity"] - df["returned_quantity"]).astype(int)
    df["gross_sales"] = np.where(is_cancelled, 0.0, df["quantity"] * df["unit_price"]).round(2)
    df["discount_amount"] = np.where(
        is_cancelled, 0.0, df["gross_sales"] * (df["discount_pct"] / 100.0)
    ).round(2)
    df["net_revenue"] = np.where(
        is_cancelled,
        0.0,
        df["net_quantity"] * df["unit_price"] * (1.0 - df["discount_pct"] / 100.0),
    ).round(2)
    df["total_cost"] = np.where(is_cancelled, 0.0, df["net_quantity"] * df["unit_cost"]).round(2)
    df["profit"] = (df["net_revenue"] - df["total_cost"]).round(2)

    df["order_date"] = df["order_date"].dt.date

    cleaned_count = int(len(df))
    if cleaned_count == 0:
        raise ValidationAppError(
            "No valid sales rows remained after validation.",
            details={"invalid_reasons": invalid_reasons},
        )

    # Quality score (0-100)
    retention_ratio = cleaned_count / max(raw_row_count, 1)
    missing_penalty = min(15.0, (sum(missing_before.values()) / max(raw_row_count * 10, 1)) * 100.0)
    quality_score = round(max(0.0, min(100.0, retention_ratio * 100.0 - missing_penalty * 0.4)), 1)

    quality_report: Dict[str, Any] = {
        "raw_row_count": raw_row_count,
        "valid_row_count": cleaned_count,
        "duplicate_count": duplicate_count,
        "invalid_row_count": invalid_row_count,
        "invalid_reasons": invalid_reasons,
        "missing_values_detected": missing_before,
        "imputed_values": imputed_counts,
        "matched_columns": matched_fields,
        "unmatched_columns": [str(c) for c in original_columns if c not in rename_map],
        "unique_customers": int(df["customer_id"].nunique()),
        "unique_orders": int(df["order_id"].nunique()),
        "unique_brands": int(df["brand_name"].nunique()),
        "unique_products": int(df["product_id"].nunique()),
        "date_min": min(df["order_date"]).isoformat(),
        "date_max": max(df["order_date"]).isoformat(),
        "total_net_revenue": round(float(df["net_revenue"].sum()), 2),
        "total_profit": round(float(df["profit"].sum()), 2),
        "status_breakdown": {str(k): int(v) for k, v in df["order_status"].value_counts().to_dict().items()},
        "quality_score": quality_score,
        "warnings": _build_warnings(df, duplicate_count, invalid_row_count, missing_before),
    }

    return df[CANONICAL_COLUMNS].copy(), quality_report


def _build_warnings(
    df: pd.DataFrame,
    duplicate_count: int,
    invalid_row_count: int,
    missing_before: Dict[str, int],
) -> List[str]:
    warnings: List[str] = []
    if duplicate_count > 0:
        warnings.append(f"Removed {duplicate_count:,} duplicate line-item records.")
    if invalid_row_count > 0:
        warnings.append(f"Excluded {invalid_row_count:,} invalid rows failing required field/date/price checks.")
    if "unit_cost" in missing_before:
        warnings.append("Missing unit_cost values were estimated using the dataset's median cost-to-price ratio.")
    if int(df["customer_id"].nunique()) < 10:
        warnings.append("Fewer than 10 unique customers detected; K-Means clustering requires at least 6 customers.")
    if (df["net_revenue"] < 0).any():
        warnings.append("Negative revenue rows detected after discount/return adjustments.")
    return warnings


def build_preview_payload(df: pd.DataFrame, quality_report: Dict[str, Any], limit: int = 25) -> Dict[str, Any]:
    preview_df = df.head(limit).copy()
    preview_df["order_date"] = preview_df["order_date"].astype(str)
    records = preview_df.replace({np.nan: None}).to_dict(orient="records")
    # Convert any pandas NA cleanly to None for JSON serialization
    cleaned_records = []
    for row in records:
        cleaned_records.append({k: (None if pd.isna(v) else v) for k, v in row.items()})
    return {
        "columns": list(preview_df.columns),
        "preview_rows": cleaned_records,
        "quality_report": quality_report,
    }


def import_dataframe_to_dataset(
    db: Session,
    dataset: Dataset,
    df: pd.DataFrame,
    quality_report: Dict[str, Any],
    progress_cb: Optional[Callable[[int, str], None]] = None,
    chunk_size: int = 2000,
) -> Dataset:
    """Bulk-insert cleaned records into sales_records in transactional chunks."""
    if progress_cb:
        progress_cb(15, "Preparing records for database import...")

    dataset.status = "importing"
    db.flush()

    records: List[Dict[str, Any]] = []
    for row in df.itertuples(index=False):
        age_val = None if pd.isna(row.customer_age) else int(row.customer_age)
        rating_val = None if pd.isna(row.customer_rating) else float(row.customer_rating)
        records.append(
            {
                "dataset_id": dataset.id,
                "customer_id": str(row.customer_id)[:64],
                "customer_age": age_val,
                "city": str(row.city)[:100],
                "state": str(row.state)[:100],
                "order_id": str(row.order_id)[:64],
                "product_id": str(row.product_id)[:64],
                "product_name": str(row.product_name)[:180],
                "brand_name": str(row.brand_name)[:80],
                "tshirt_category": str(row.tshirt_category)[:60],
                "colour": str(row.colour)[:40],
                "size": str(row.size)[:16],
                "quantity": int(row.quantity),
                "unit_price": float(row.unit_price),
                "discount_pct": float(row.discount_pct),
                "unit_cost": float(row.unit_cost),
                "order_date": row.order_date,
                "order_status": str(row.order_status)[:32],
                "payment_method": str(row.payment_method)[:40],
                "ecommerce_platform": str(row.ecommerce_platform)[:60],
                "customer_rating": rating_val,
                "returned_quantity": int(row.returned_quantity),
                "net_quantity": int(row.net_quantity),
                "gross_sales": float(row.gross_sales),
                "discount_amount": float(row.discount_amount),
                "net_revenue": float(row.net_revenue),
                "total_cost": float(row.total_cost),
                "profit": float(row.profit),
            }
        )

    total = len(records)
    inserted = 0
    for start in range(0, total, chunk_size):
        chunk = records[start : start + chunk_size]
        db.execute(insert(SalesRecord), chunk)
        inserted += len(chunk)
        if progress_cb:
            pct = 20 + int((inserted / max(total, 1)) * 70)
            progress_cb(pct, f"Imported {inserted:,} of {total:,} records...")

    dataset.status = "ready"
    dataset.row_count = quality_report["valid_row_count"]
    dataset.raw_row_count = quality_report["raw_row_count"]
    dataset.duplicate_count = quality_report["duplicate_count"]
    dataset.invalid_row_count = quality_report["invalid_row_count"]
    dataset.unique_customers = quality_report["unique_customers"]
    dataset.unique_orders = quality_report["unique_orders"]
    dataset.unique_brands = quality_report["unique_brands"]
    dataset.date_min = min(df["order_date"])
    dataset.date_max = max(df["order_date"])
    dataset.quality_report = quality_report
    dataset.data_version = (dataset.data_version or 0) + 1
    dataset.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(dataset)

    # Invalidate caches immediately
    analytics_cache.invalidate_dataset(dataset.id)
    dataframe_cache.invalidate_dataset(dataset.id)

    if progress_cb:
        progress_cb(100, f"Successfully imported {total:,} records.")
    return dataset
