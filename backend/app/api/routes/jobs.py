"""Background jobs status & audit routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.security import get_current_user
from app.db.models import AuditLog, BackgroundJob, User
from app.db.session import get_db

router = APIRouter(prefix="/jobs", tags=["Background Jobs"])


def _serialize_job(j: BackgroundJob) -> dict:
    return {
        "id": j.id,
        "dataset_id": j.dataset_id,
        "job_type": j.job_type,
        "title": j.title,
        "status": j.status,
        "progress": j.progress,
        "stage_message": j.stage_message,
        "result": j.result,
        "error_message": j.error_message,
        "attempts": j.attempts,
        "started_at": j.started_at.isoformat() if j.started_at else None,
        "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        "created_at": j.created_at.isoformat(),
    }


@router.get("")
def list_jobs(
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.owner_id == current_user.id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(limit)
        .all()
    )
    return {"items": [_serialize_job(j) for j in rows]}


@router.get("/audit")
def list_audit_logs(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(AuditLog)
        .filter(AuditLog.owner_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": a.id,
                "action": a.action,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "details": a.details,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    }


@router.get("/{job_id}")
def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    j = db.query(BackgroundJob).filter(BackgroundJob.id == job_id, BackgroundJob.owner_id == current_user.id).first()
    if not j:
        raise NotFoundError("Job not found.")
    return _serialize_job(j)
