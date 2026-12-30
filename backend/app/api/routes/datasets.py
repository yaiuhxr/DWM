"""Dataset upload, validation preview, background import, sample downloads, and dataset isolation."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.cache import analytics_cache, dataframe_cache
from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.security import get_current_user
from app.db.models import AuditLog, Dataset, SalesRecord, User
from app.db.session import get_db
from app.schemas import DatasetRenameRequest, DatasetResponse
from app.services.bootstrap import seed_demo_dataset_for_user
from app.services.data_generator import save_sample_files
from app.services.data_pipeline import (
    build_preview_payload,
    compute_sha256,
    import_dataframe_to_dataset,
    map_and_clean_dataframe,
    read_tabular_bytes,
)
from app.services.job_service import create_job, submit_job
from app.services.ml_pipeline import train_kmeans_model
from app.utils.file_security import safe_resolve_within, validate_data_upload
from app.utils.formatting import safe_filename

router = APIRouter(prefix="/datasets", tags=["Dataset Management"])


def resolve_user_dataset(db: Session, user: User, dataset_id: Optional[str] = None) -> Dataset:
    target_id = dataset_id or user.active_dataset_id
    if target_id:
        ds = db.query(Dataset).filter(Dataset.id == target_id, Dataset.owner_id == user.id).first()
        if ds:
            return ds
        if dataset_id:
            raise NotFoundError("Dataset not found or access denied.")
    # Fall back to newest ready dataset owned by user
    ds = (
        db.query(Dataset)
        .filter(Dataset.owner_id == user.id, Dataset.status == "ready")
        .order_by(Dataset.created_at.desc())
        .first()
    )
    if not ds:
        raise NotFoundError("No dataset available yet. Upload a CSV/XLSX file or load the demonstration dataset.")
    return ds


@router.get("", response_model=list[DatasetResponse])
def list_datasets(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Dataset)
        .filter(Dataset.owner_id == current_user.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    return [DatasetResponse.model_validate(r) for r in rows]


@router.get("/sample")
def download_sample_dataset(
    fmt: str = Query(default="csv", pattern="^(csv|xlsx)$"),
):
    settings = get_settings()
    csv_path, xlsx_path = save_sample_files(settings.samples_dir)
    if fmt == "xlsx":
        return FileResponse(
            path=str(xlsx_path),
            filename="retailiq_demo_tshirt_sales_sample.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    return FileResponse(
        path=str(csv_path),
        filename="retailiq_demo_tshirt_sales_full.csv",
        media_type="text/csv",
    )


@router.post("/load-demo", status_code=status.HTTP_202_ACCEPTED)
def load_demo_dataset(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = create_job(
        db=db,
        owner_id=current_user.id,
        job_type="dataset_import",
        title="Load Synthetic T-Shirt Demo Dataset (18,000+ rows)",
    )

    def _worker(wdb: Session, progress):
        progress(15, "Loading synthetic demonstration dataset...")
        user = wdb.query(User).filter(User.id == current_user.id).first()
        ds = seed_demo_dataset_for_user(wdb, user, set_active=True)
        return {"dataset_id": ds.id, "name": ds.name, "row_count": ds.row_count}

    submit_job(job.id, _worker)
    return {"success": True, "job_id": job.id, "message": "Demonstration dataset import started."}


@router.post("/preview")
async def preview_upload(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stage uploaded CSV/XLSX, validate & clean, return data quality report and preview rows BEFORE import."""
    settings = get_settings()
    content = await file.read()
    ext, original_name = validate_data_upload(file.filename or "", content, max_mb=settings.max_upload_mb)
    file_hash = compute_sha256(content)

    dup_ds = (
        db.query(Dataset)
        .filter(Dataset.owner_id == current_user.id, Dataset.file_hash == file_hash)
        .first()
    )

    raw_df = read_tabular_bytes(content, ext)
    clean_df, quality_report = map_and_clean_dataframe(raw_df)
    preview = build_preview_payload(clean_df, quality_report, limit=25)

    # Persist staged upload securely for subsequent confirm-import call
    stage_token = f"{current_user.id[:8]}_{uuid.uuid4().hex[:16]}{ext}"
    stage_path = safe_resolve_within(settings.uploads_dir, settings.uploads_dir / stage_token)
    stage_path.write_bytes(content)

    return {
        "stage_token": stage_token,
        "source_filename": safe_filename(original_name, "uploaded_data"),
        "file_hash": file_hash,
        "duplicate_dataset_warning": {
            "exists": dup_ds is not None,
            "existing_dataset_name": dup_ds.name if dup_ds else None,
        },
        **preview,
    }


@router.post("/import", status_code=status.HTTP_202_ACCEPTED)
def confirm_import(
    stage_token: str = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    is_synthetic: bool = Form(False),
    auto_train_ml: bool = Form(True),
    allow_duplicate_file: bool = Form(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Import a previously validated/staged file asynchronously into PostgreSQL/SQLite."""
    settings = get_settings()
    if not stage_token.startswith(f"{current_user.id[:8]}_"):
        raise ValidationAppError("Invalid staged upload token.")

    stage_path = safe_resolve_within(settings.uploads_dir, settings.uploads_dir / Path(stage_token).name)
    if not stage_path.exists():
        raise NotFoundError("Staged upload has expired or does not exist. Please upload again.")

    content = stage_path.read_bytes()
    file_hash = compute_sha256(content)
    if not allow_duplicate_file:
        dup_ds = (
            db.query(Dataset)
            .filter(Dataset.owner_id == current_user.id, Dataset.file_hash == file_hash)
            .first()
        )
        if dup_ds:
            raise ConflictError(
                f"This exact file was already imported as '{dup_ds.name}'. "
                "Enable duplicate override if you intend to import it again."
            )

    ext = stage_path.suffix.lower()
    dataset = Dataset(
        owner_id=current_user.id,
        name=name.strip()[:180] or "Uploaded Sales Dataset",
        description=description.strip()[:1000] or None,
        source_filename=safe_filename(stage_path.name, "upload"),
        file_hash=file_hash,
        is_synthetic=bool(is_synthetic),
        status="pending",
        currency="INR",
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)

    job = create_job(
        db=db,
        owner_id=current_user.id,
        dataset_id=dataset.id,
        job_type="dataset_import",
        title=f"Import dataset: {dataset.name}",
        payload={"stage_token": stage_token, "auto_train_ml": auto_train_ml},
    )

    def _worker(wdb: Session, progress):
        ds = wdb.query(Dataset).filter(Dataset.id == dataset.id).first()
        try:
            progress(10, "Parsing and cleaning dataset records...")
            raw_df = read_tabular_bytes(content, ext)
            clean_df, q_report = map_and_clean_dataframe(raw_df)
            ds = import_dataframe_to_dataset(wdb, ds, clean_df, q_report, progress_cb=progress)

            user = wdb.query(User).filter(User.id == current_user.id).first()
            if user:
                user.active_dataset_id = ds.id
                wdb.commit()

            ml_ver = None
            if auto_train_ml and q_report["unique_customers"] >= 6:
                progress(92, "Auto-training K-Means customer segmentation model...")
                try:
                    mdl = train_kmeans_model(
                        wdb, ds, owner_id=current_user.id, k_mode="auto", max_k=8, random_state=42
                    )
                    ml_ver = mdl.version
                except Exception:
                    pass

            wdb.add(
                AuditLog(
                    owner_id=current_user.id,
                    action="dataset.import",
                    entity_type="dataset",
                    entity_id=ds.id,
                    details={"row_count": ds.row_count, "ml_version": ml_ver},
                )
            )
            wdb.commit()
            return {"dataset_id": ds.id, "row_count": ds.row_count, "ml_version": ml_ver}
        except Exception:
            if ds:
                ds.status = "failed"
                wdb.commit()
            raise
        finally:
            try:
                stage_path.unlink(missing_ok=True)
            except Exception:
                pass

    submit_job(job.id, _worker)
    return {"success": True, "job_id": job.id, "dataset_id": dataset.id}


@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    return DatasetResponse.model_validate(ds)


@router.post("/{dataset_id}/activate")
def activate_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    current_user.active_dataset_id = ds.id
    db.commit()
    return {"success": True, "active_dataset_id": ds.id, "name": ds.name}


@router.patch("/{dataset_id}", response_model=DatasetResponse)
def rename_dataset(
    dataset_id: str,
    payload: DatasetRenameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    ds.name = payload.name.strip()
    if payload.description is not None:
        ds.description = payload.description.strip()
    ds.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ds)
    return DatasetResponse.model_validate(ds)


@router.get("/{dataset_id}/records")
def list_dataset_records(
    dataset_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=5, le=100),
    search: str = Query(default=""),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, dataset_id)
    q = db.query(SalesRecord).filter(SalesRecord.dataset_id == ds.id)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            SalesRecord.order_id.ilike(like)
            | SalesRecord.customer_id.ilike(like)
            | SalesRecord.brand_name.ilike(like)
            | SalesRecord.product_id.ilike(like)
            | SalesRecord.city.ilike(like)
        )
    total = q.count()
    rows = (
        q.order_by(SalesRecord.order_date.desc(), SalesRecord.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "items": [
            {
                "id": r.id,
                "order_id": r.order_id,
                "order_date": r.order_date.isoformat(),
                "customer_id": r.customer_id,
                "city": r.city,
                "state": r.state,
                "product_id": r.product_id,
                "brand_name": r.brand_name,
                "tshirt_category": r.tshirt_category,
                "colour": r.colour,
                "size": r.size,
                "quantity": r.quantity,
                "unit_price": r.unit_price,
                "discount_pct": r.discount_pct,
                "net_revenue": r.net_revenue,
                "profit": r.profit,
                "order_status": r.order_status,
                "payment_method": r.payment_method,
                "ecommerce_platform": r.ecommerce_platform,
                "returned_quantity": r.returned_quantity,
            }
            for r in rows
        ],
    }


@router.delete("/{dataset_id}")
def delete_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.owner_id == current_user.id).first()
    if not ds:
        raise NotFoundError("Dataset not found.")
    db.delete(ds)
    analytics_cache.invalidate_dataset(dataset_id)
    dataframe_cache.invalidate_dataset(dataset_id)
    if current_user.active_dataset_id == dataset_id:
        fallback = (
            db.query(Dataset)
            .filter(Dataset.owner_id == current_user.id, Dataset.id != dataset_id)
            .order_by(Dataset.created_at.desc())
            .first()
        )
        current_user.active_dataset_id = fallback.id if fallback else None
    db.add(AuditLog(owner_id=current_user.id, action="dataset.delete", entity_type="dataset", entity_id=dataset_id))
    db.commit()
    return {"success": True, "active_dataset_id": current_user.active_dataset_id}
