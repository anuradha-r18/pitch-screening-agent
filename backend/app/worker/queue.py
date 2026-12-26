"""Durable job queue on PostgreSQL (`SELECT ... FOR UPDATE SKIP LOCKED`).

No Redis/Celery needed: run as many worker processes as you like — each job is claimed by
exactly one worker, failed jobs retry with backoff, and jobs survive restarts.
"""
from __future__ import annotations

import logging
import os
import socket
import traceback
from datetime import timedelta
from typing import Callable

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.db.session import SessionLocal, is_postgres
from app.models import Job

log = logging.getLogger(__name__)

WORKER_ID = f"{socket.gethostname()}:{os.getpid()}"
STALE_AFTER = timedelta(minutes=20)

HANDLERS: dict[str, Callable[[dict], None]] = {}
FAILURE_HANDLERS: dict[str, Callable[[dict, str], None]] = {}


def handler(job_type: str, on_failure: Callable[[dict, str], None] | None = None):
    def deco(fn):
        HANDLERS[job_type] = fn
        if on_failure:
            FAILURE_HANDLERS[job_type] = on_failure
        return fn

    return deco


def enqueue(db: Session, job_type: str, payload: dict, delay_seconds: float = 0, max_attempts: int = 3) -> Job:
    job = Job(type=job_type, payload=payload, run_after=utcnow() + timedelta(seconds=delay_seconds), max_attempts=max_attempts)
    db.add(job)
    db.flush()
    return job


def _claim(db: Session) -> Job | None:
    now = utcnow()
    # Recover jobs whose worker died mid-run.
    db.execute(
        update(Job).where(Job.status == "running", Job.locked_at < now - STALE_AFTER).values(status="queued", locked_by=None)
    )
    q = select(Job).where(Job.status == "queued", Job.run_after <= now).order_by(Job.id).limit(1)
    if is_postgres():
        q = q.with_for_update(skip_locked=True)
    job = db.execute(q).scalar_one_or_none()
    if job is None:
        db.commit()
        return None
    job.status = "running"
    job.locked_at = now
    job.locked_by = WORKER_ID
    job.attempts += 1
    db.commit()
    return job


def run_one() -> bool:
    """Claim and execute a single job. Returns True if a job was processed."""
    with SessionLocal() as db:
        job = _claim(db)
        if job is None:
            return False
        job_id, job_type, payload, attempts, max_attempts = job.id, job.type, dict(job.payload or {}), job.attempts, job.max_attempts

    fn = HANDLERS.get(job_type)
    error = None
    try:
        if fn is None:
            raise RuntimeError(f"no handler for job type {job_type}")
        log.info("job %s (%s) started, attempt %d", job_id, job_type, attempts)
        fn(payload)
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
        log.error("job %s (%s) failed: %s\n%s", job_id, job_type, error, traceback.format_exc())

    with SessionLocal() as db:
        job = db.get(Job, job_id)
        if error is None:
            job.status, job.finished_at, job.last_error = "done", utcnow(), None
        elif attempts < max_attempts:
            job.status = "queued"
            job.last_error = error[:4000]
            job.run_after = utcnow() + timedelta(seconds=min(600, 20 * 3 ** (attempts - 1)))
        else:
            job.status, job.finished_at, job.last_error = "failed", utcnow(), error[:4000]
        db.commit()

    if error is not None and attempts >= max_attempts and job_type in FAILURE_HANDLERS:
        try:
            FAILURE_HANDLERS[job_type](payload, error)
        except Exception:  # noqa: BLE001
            log.exception("failure handler for job %s crashed", job_id)
    return True
