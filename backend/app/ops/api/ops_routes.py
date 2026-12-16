from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.chief_of_staff import verify_write_access
from app.database.db import get_db
from app.ops.models.ops_models import AlertRecord, BackupRecord, JobQueueRecord, PlatformDeployment
from app.ops.services.ops_service import ops_service

router = APIRouter(tags=["Module 7 - Infrastructure & DevOps"])


class JobCreateInput(BaseModel):
    job_type: str
    payload: dict = {}


class AlertCreateInput(BaseModel):
    severity: str = "MEDIUM"
    service: str
    message: str


class DeployInput(BaseModel):
    app_version: str
    environment: str = "staging"


@router.get("/api/v1/ops/health")
def ops_health(db: Session = Depends(get_db)):
    return ops_service.system_health(db)


@router.post("/api/v1/ops/backups", status_code=201, dependencies=[Depends(verify_write_access)])
def create_backup(db: Session = Depends(get_db)):
    b = ops_service.create_backup(db)
    return {"backup_id": b.backup_id, "size_bytes": b.size_bytes, "checksum_sha256": b.checksum_sha256, "verified": b.verified}


@router.get("/api/v1/ops/backups")
def list_backups(db: Session = Depends(get_db)):
    rows = db.scalars(select(BackupRecord).order_by(BackupRecord.created_at.desc()).limit(20)).all()
    return [{"backup_id": r.backup_id, "size_bytes": r.size_bytes, "verified": r.verified, "created_at": r.created_at} for r in rows]


@router.post("/api/v1/ops/backups/{backup_id}/verify")
def verify_backup(backup_id: str, db: Session = Depends(get_db)):
    ok, msg = ops_service.verify_backup(db, backup_id)
    if not ok and "not found" in msg.lower():
        raise HTTPException(status_code=404, detail=msg)
    return {"backup_id": backup_id, "verified": ok, "message": msg}


@router.post("/api/v1/ops/jobs", status_code=201, dependencies=[Depends(verify_write_access)])
def enqueue_job(payload: JobCreateInput, db: Session = Depends(get_db)):
    j = ops_service.enqueue_job(db, payload.job_type, payload.payload)
    return {"job_id": j.job_id, "job_type": j.job_type, "status": j.status}


@router.get("/api/v1/ops/jobs")
def list_jobs(db: Session = Depends(get_db)):
    rows = db.scalars(select(JobQueueRecord).order_by(JobQueueRecord.created_at.desc()).limit(30)).all()
    return [{"job_id": r.job_id, "job_type": r.job_type, "status": r.status, "created_at": r.created_at} for r in rows]


@router.post("/api/v1/ops/alerts", status_code=201, dependencies=[Depends(verify_write_access)])
def create_alert(payload: AlertCreateInput, db: Session = Depends(get_db)):
    a = ops_service.create_alert(db, payload.severity, payload.service, payload.message)
    return {"alert_id": a.alert_id, "severity": a.severity, "resolved": a.resolved}


@router.get("/api/v1/ops/alerts")
def list_alerts(db: Session = Depends(get_db)):
    rows = db.scalars(select(AlertRecord).order_by(AlertRecord.created_at.desc()).limit(30)).all()
    return [{"alert_id": r.alert_id, "severity": r.severity, "service": r.service, "message": r.message, "resolved": r.resolved} for r in rows]


@router.post("/api/v1/ops/deployments", status_code=201, dependencies=[Depends(verify_write_access)])
def create_deployment(payload: DeployInput, db: Session = Depends(get_db)):
    d = ops_service.create_deployment(db, payload.app_version, payload.environment)
    return {"deployment_id": d.deployment_id, "app_version": d.app_version, "environment": d.environment, "status": d.status}


@router.get("/api/v1/ops/deployments")
def list_deployments(db: Session = Depends(get_db)):
    rows = db.scalars(select(PlatformDeployment).order_by(PlatformDeployment.created_at.desc()).limit(20)).all()
    return [{"deployment_id": r.deployment_id, "app_version": r.app_version, "environment": r.environment, "status": r.status, "created_at": r.created_at} for r in rows]
