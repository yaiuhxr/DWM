"""Persistent background job queue backed by SQLAlchemy + ThreadPoolExecutor."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import BackgroundJob
from app.db.session import session_scope

logger = get_logger("retailiq.jobs")

_executor: ThreadPoolExecutor | None = None


def get_executor() -> ThreadPoolExecutor:
    global _executor
    if _executor is None:
        settings = get_settings()
        _executor = ThreadPoolExecutor(
            max_workers=max(2, settings.max_background_workers),
            thread_name_prefix="retailiq-worker",
        )
    return _executor


def shutdown_executor() -> None:
    global _executor
    if _executor is not None:
        _executor.shutdown(wait=False, cancel_futures=False)
        _executor = None


def recover_stale_jobs() -> int:
    """On startup, mark orphaned running/queued jobs as failed so users can safely retry."""
    try:
        with session_scope() as db:
            stale = (
                db.query(BackgroundJob)
                .filter(BackgroundJob.status.in_(["running", "queued"]))
                .all()
            )
            for job in stale:
                job.status = "failed"
                job.error_message = "Interrupted by server restart. Click Retry to re-run."
                job.completed_at = datetime.now(timezone.utc)
            return len(stale)
    except Exception as exc:
        logger.warning("Could not recover stale jobs: %s", exc)
        return 0


def create_job(
    db: Session,
    owner_id: str,
    job_type: str,
    title: str,
    dataset_id: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
) -> BackgroundJob:
    job = BackgroundJob(
        owner_id=owner_id,
        dataset_id=dataset_id,
        job_type=job_type,
        title=title,
        status="queued",
        progress=0,
        stage_message="Queued for processing...",
        payload=payload or {},
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def submit_job(
    job_id: str,
    worker_fn: Callable[[Session, Callable[[int, str], None]], Dict[str, Any]],
) -> None:
    """Submit a task to the executor with persistent status, progress, and safe failure recovery."""

    def _run() -> None:
        def _progress(pct: int, msg: str) -> None:
            try:
                with session_scope() as pdb:
                    j = pdb.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
                    if j:
                        j.progress = max(0, min(100, int(pct)))
                        j.stage_message = msg[:250]
            except Exception:
                pass

        try:
            with session_scope() as sdb:
                j = sdb.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
                if not j:
                    return
                j.status = "running"
                j.attempts = (j.attempts or 0) + 1
                j.started_at = datetime.now(timezone.utc)
                j.progress = 5
                j.stage_message = "Starting task..."

            with session_scope() as wdb:
                result = worker_fn(wdb, _progress)

            with session_scope() as fdb:
                j = fdb.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
                if j:
                    j.status = "completed"
                    j.progress = 100
                    j.result = result or {}
                    if not j.stage_message or "Starting" in j.stage_message:
                        j.stage_message = "Completed successfully."
                    j.error_message = None
                    j.completed_at = datetime.now(timezone.utc)
        except Exception as exc:
            logger.error("Background job %s failed: %s", job_id, exc, exc_info=True)
            safe_msg = str(exc)[:300]
            # Avoid exposing raw SQL or file paths
            if "sqlalchemy" in safe_msg.lower() or "psycopg" in safe_msg.lower():
                safe_msg = "A database error occurred while executing this job."
            try:
                with session_scope() as edb:
                    j = edb.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
                    if j:
                        j.status = "failed"
                        j.error_message = safe_msg
                        j.stage_message = "Failed — see error details."
                        j.completed_at = datetime.now(timezone.utc)
            except Exception:
                pass

    get_executor().submit(_run)
