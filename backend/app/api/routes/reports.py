"""Report Studio routes: templates, logo upload, HTML preview, async PDF/XLSX/CSV/PNG/SVG exports & history."""
from __future__ import annotations

import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.orm import Session

from app.api.routes.datasets import resolve_user_dataset
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.security import get_current_user
from app.db.models import AuditLog, Report, User
from app.db.session import get_db
from app.schemas import ReportCreateRequest
from app.services.analytics_service import get_active_model
from app.services.chart_renderer import THEMES
from app.services.job_service import create_job, submit_job
from app.services.report_service import (
    ALL_SECTIONS,
    AVAILABLE_CHARTS,
    REPORT_TEMPLATES,
    cleanup_expired_reports,
    generate_report_artifact,
    render_html_preview,
)
from app.utils.file_security import safe_resolve_within, validate_logo_upload

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "png": "image/png",
    "svg": "image/svg+xml",
}


def _serialize_report(r: Report) -> dict:
    return {
        "id": r.id,
        "dataset_id": r.dataset_id,
        "model_id": r.model_id,
        "job_id": r.job_id,
        "title": r.title,
        "template_id": r.template_id,
        "export_format": r.export_format,
        "orientation": r.orientation,
        "theme": r.theme,
        "status": r.status,
        "progress": r.progress,
        "file_name": r.file_name,
        "file_size_bytes": r.file_size_bytes,
        "page_count": r.page_count,
        "qa_summary": r.qa_summary,
        "error_message": r.error_message,
        "config": r.config,
        "created_at": r.created_at.isoformat(),
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
        "expires_at": r.expires_at.isoformat() if r.expires_at else None,
    }


@router.get("/meta")
def report_metadata():
    return {
        "templates": REPORT_TEMPLATES,
        "sections": ALL_SECTIONS,
        "charts": AVAILABLE_CHARTS,
        "themes": [{"id": k, "name": v["name"], "primary": v["primary"], "accent": v["accent"], "secondary": v["secondary"]} for k, v in THEMES.items()],
    }


@router.post("/logo")
async def upload_logo(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    content = await file.read()
    ext = validate_logo_upload(file.filename or "", content, max_mb=settings.max_logo_mb)
    logo_id = f"{current_user.id[:8]}_{uuid.uuid4().hex[:12]}{ext}"
    out_path = safe_resolve_within(settings.logos_dir, settings.logos_dir / logo_id)
    out_path.write_bytes(content)
    return {"success": True, "logo_id": logo_id, "filename": file.filename}


@router.post("/preview", response_class=HTMLResponse)
def preview_report_html(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ds = resolve_user_dataset(db, current_user, payload.dataset_id)
    html = render_html_preview(db, ds, payload.model_dump(), current_user.id)
    return HTMLResponse(content=html)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def create_report(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cleanup_expired_reports(db)
    ds = resolve_user_dataset(db, current_user, payload.dataset_id)
    active_model = get_active_model(db, ds.id)

    report = Report(
        owner_id=current_user.id,
        dataset_id=ds.id,
        model_id=active_model.id if active_model else None,
        title=payload.title.strip(),
        template_id=payload.template_id,
        export_format=payload.export_format.lower(),
        orientation=payload.orientation,
        theme=payload.theme,
        status="queued",
        progress=0,
        config=payload.model_dump(),
        dataset_snapshot_version=ds.data_version,
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    job = create_job(
        db=db,
        owner_id=current_user.id,
        dataset_id=ds.id,
        job_type="report_generation",
        title=f"Export {payload.export_format.upper()}: {report.title}",
        payload={"report_id": report.id},
    )
    report.job_id = job.id
    db.commit()

    def _worker(wdb: Session, progress):
        return generate_report_artifact(wdb, report.id, progress_cb=progress)

    submit_job(job.id, _worker)
    db.add(AuditLog(owner_id=current_user.id, action="report.create", entity_type="report", entity_id=report.id, details={"format": report.export_format}))
    db.commit()

    return {"success": True, "report": _serialize_report(report), "job_id": job.id}


@router.get("")
def list_reports(
    limit: int = Query(default=40, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(Report)
        .filter(Report.owner_id == current_user.id)
        .order_by(Report.created_at.desc())
        .limit(limit)
        .all()
    )
    return {"items": [_serialize_report(r) for r in rows]}


@router.get("/{report_id}")
def get_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id, Report.owner_id == current_user.id).first()
    if not r:
        raise NotFoundError("Report not found.")
    return _serialize_report(r)


@router.post("/{report_id}/retry", status_code=status.HTTP_202_ACCEPTED)
def retry_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id, Report.owner_id == current_user.id).first()
    if not r:
        raise NotFoundError("Report not found.")
    r.status = "queued"
    r.progress = 0
    r.error_message = None
    job = create_job(
        db=db,
        owner_id=current_user.id,
        dataset_id=r.dataset_id,
        job_type="report_generation",
        title=f"Retry {r.export_format.upper()}: {r.title}",
        payload={"report_id": r.id},
    )
    r.job_id = job.id
    db.commit()

    def _worker(wdb: Session, progress):
        return generate_report_artifact(wdb, r.id, progress_cb=progress)

    submit_job(job.id, _worker)
    return {"success": True, "report": _serialize_report(r), "job_id": job.id}


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    r = db.query(Report).filter(Report.id == report_id, Report.owner_id == current_user.id).first()
    if not r:
        raise NotFoundError("Report not found.")
    if r.status != "completed" or not r.file_path:
        raise NotFoundError("Report file is not ready yet.")
    target = safe_resolve_within(settings.reports_dir, Path(r.file_path))
    if not target.exists():
        raise NotFoundError("Report file is no longer available on disk.")
    return FileResponse(
        path=str(target),
        filename=r.file_name or target.name,
        media_type=MEDIA_TYPES.get(r.export_format.lower(), "application/octet-stream"),
    )


@router.delete("/{report_id}")
def delete_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    r = db.query(Report).filter(Report.id == report_id, Report.owner_id == current_user.id).first()
    if not r:
        raise NotFoundError("Report not found.")
    if r.file_path:
        try:
            Path(r.file_path).unlink(missing_ok=True)
        except Exception:
            pass
    db.delete(r)
    db.commit()
    return {"success": True}
