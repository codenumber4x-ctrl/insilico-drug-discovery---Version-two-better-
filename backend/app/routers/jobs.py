"""/jobs — job status + cancellation."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Job, JobStatus
from app.db.session import get_db
from app.schemas.resources import JobOut

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=list[JobOut])
def list_jobs(
    run_id: str | None = None,
    project_id: str | None = None,
    db: Session = Depends(get_db),
) -> list[Job]:
    stmt = select(Job).order_by(Job.created_at.desc())
    if run_id:
        stmt = stmt.where(Job.run_id == run_id)
    if project_id:
        stmt = stmt.where(Job.project_id == project_id)
    return list(db.scalars(stmt))


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, db: Session = Depends(get_db)) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/{job_id}/cancel", response_model=JobOut)
def cancel_job(job_id: str, db: Session = Depends(get_db)) -> Job:
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status in (JobStatus.succeeded, JobStatus.failed):
        raise HTTPException(status_code=409, detail="Job already finished")
    # Best-effort Celery revoke is attempted by the engine; here we mark intent.
    job.status = JobStatus.cancelled
    db.commit()
    db.refresh(job)
    return job
