import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.evidence.evidence_service import evidence_service
from app.ops.models.ops_models import AlertRecord, BackupRecord, JobQueueRecord, PlatformDeployment


class OpsService:
    """Module 7 Database Backup/Restore, Job Queue, Alerts, and Deployment Service."""

    def create_backup(self, db: Session, db_file: Path | None = None) -> BackupRecord:
        backup_dir = get_settings().data_dir / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_id = f"bkp_{uuid.uuid4().hex[:10]}"
        dest_path = backup_dir / f"{backup_id}.db"

        if db_file is not None:
            if not db_file.exists():
                raise FileNotFoundError(f"Database file '{db_file}' does not exist.")
            src_conn = sqlite3.connect(str(db_file))
            try:
                with sqlite3.connect(str(dest_path)) as dst_conn:
                    src_conn.backup(dst_conn)
            finally:
                src_conn.close()
        else:
            source = db.connection().connection.driver_connection
            with sqlite3.connect(str(dest_path)) as dst_conn:
                source.backup(dst_conn)

        raw = dest_path.read_bytes()
        checksum = hashlib.sha256(raw).hexdigest()
        rec = BackupRecord(
            backup_id=backup_id,
            file_path=str(dest_path),
            size_bytes=len(raw),
            checksum_sha256=checksum,
            verified=True,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    def verify_backup(self, db: Session, backup_id: str) -> tuple[bool, str]:
        rec = db.get(BackupRecord, backup_id)
        if not rec:
            return False, "Backup record not found."
        p = Path(rec.file_path)
        if not p.exists():
            return False, "Backup file missing."
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        ok = actual == rec.checksum_sha256
        rec.verified = ok
        db.commit()
        return ok, "Checksum verified." if ok else "Checksum mismatch!"

    def enqueue_job(self, db: Session, job_type: str, payload: dict) -> JobQueueRecord:
        job = JobQueueRecord(
            job_id=f"job_{uuid.uuid4().hex[:10]}",
            job_type=job_type,
            status="QUEUED",
            payload_json=json.dumps(payload),
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    def create_alert(self, db: Session, severity: str, service: str, message: str) -> AlertRecord:
        al = AlertRecord(
            alert_id=f"alt_{uuid.uuid4().hex[:10]}",
            severity=severity,
            service=service,
            message=message,
        )
        db.add(al)
        db.commit()
        db.refresh(al)
        return al

    def create_deployment(self, db: Session, app_version: str, environment: str) -> PlatformDeployment:
        dep = PlatformDeployment(
            deployment_id=f"pdep_{uuid.uuid4().hex[:10]}",
            app_version=app_version,
            environment=environment,
            status="ACTIVE",
        )
        db.add(dep)
        db.commit()
        db.refresh(dep)
        return dep

    def system_health(self, db: Session) -> dict:
        queued_jobs = int(db.scalar(select(func.count(JobQueueRecord.job_id)).where(JobQueueRecord.status == "QUEUED")) or 0)
        open_alerts = int(db.scalar(select(func.count(AlertRecord.alert_id)).where(AlertRecord.resolved.is_(False))) or 0)
        total_backups = int(db.scalar(select(func.count(BackupRecord.backup_id))) or 0)
        return {
            "status": "ok",
            "database": "sqlite-connected",
            "queued_jobs": queued_jobs,
            "open_alerts": open_alerts,
            "total_backups": total_backups,
            "evidence_by_module": evidence_service.summary_by_module(db),
        }


ops_service = OpsService()
