import json
import hashlib
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.chief_of_staff import verify_write_access
from app.database.db import get_db
from app.evidence.evidence_service import evidence_service
from app.memory.models.memory_models import (
    KnowledgeEntity,
    KnowledgeRelationship,
    MemoryAccessLog,
    MemoryConflict,
    MemoryIngestionJob,
    MemoryRecord,
    MemoryReview,
)
from app.memory.schemas.memory import (
    KnowledgeEntityCreate,
    KnowledgeEntityOut,
    KnowledgeRelationshipCreate,
    KnowledgeRelationshipOut,
    MemoryCreateRequest,
    MemoryRecordOut,
    MemorySearchRequest,
    MemoryUpdateRequest,
    RankedMemoryOut,
    VerificationStatus,
)
from app.memory.services.memory_service import _record_to_out, memory_service
from app.memory.services.vector_store import reindex_all_embeddings

router = APIRouter(tags=["Module 3 - Persistent Memory & Knowledge Graph"])


@router.post("/api/v1/memory", status_code=201, dependencies=[Depends(verify_write_access)])
def create_memory(payload: MemoryCreateRequest, db: Session = Depends(get_db)):
    record, is_dup = memory_service.create_memory(db, payload)
    evidence_service.record(
        db,
        module_id="module_3",
        component_id="memory_service",
        operation_type="memory_ingestion",
        event_type="memory.duplicate" if is_dup else "memory.created",
        actual_outcome="duplicate_skipped" if is_dup else "created",
        validation_status="duplicate" if is_dup else "passed",
        execution_id=payload.execution_id,
        agent_id=payload.owner_agent_id,
        output_reference=record.memory_id,
        source_references=record.source_references,
        metadata={"memory_type": record.memory_type.value, "category": record.category, "visibility_scope": record.visibility_scope.value, "verification_status": record.verification_status.value},
        dedupe_key=f"memory-ingestion:{record.memory_id}:{'duplicate' if is_dup else 'created'}",
    )
    db.commit()
    return {"record": record, "duplicate_detected": is_dup}


@router.get("/api/v1/memory", response_model=list[MemoryRecordOut])
def list_memories(
    include_archived: bool = False,
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[MemoryRecordOut]:
    stmt = select(MemoryRecord)
    if not include_archived:
        stmt = stmt.where(MemoryRecord.is_archived.is_(False))
    rows = db.scalars(stmt.order_by(MemoryRecord.updated_at.desc()).limit(limit)).all()
    return [_record_to_out(r) for r in rows]


@router.get("/api/v1/memory/analytics")
def memory_analytics(db: Session = Depends(get_db)):
    total = int(db.scalar(select(func.count(MemoryRecord.memory_id))) or 0)
    verified = int(
        db.scalar(
            select(func.count(MemoryRecord.memory_id)).where(
                MemoryRecord.verification_status == VerificationStatus.VERIFIED.value
            )
        )
        or 0
    )
    pending_reviews = int(
        db.scalar(select(func.count(MemoryReview.review_id)).where(MemoryReview.status == "pending")) or 0
    )
    open_conflicts = int(
        db.scalar(select(func.count(MemoryConflict.conflict_id)).where(MemoryConflict.status == "open")) or 0
    )
    entities = int(db.scalar(select(func.count(KnowledgeEntity.entity_id))) or 0)
    relationships = int(db.scalar(select(func.count(KnowledgeRelationship.relationship_id))) or 0)
    return {
        "total_memories": total,
        "verified_memories": verified,
        "pending_reviews": pending_reviews,
        "open_conflicts": open_conflicts,
        "knowledge_entities": entities,
        "knowledge_relationships": relationships,
    }


@router.get("/api/v1/memory/reviews")
def list_reviews(db: Session = Depends(get_db)):
    rows = db.scalars(select(MemoryReview).order_by(MemoryReview.created_at.desc())).all()
    return [
        {
            "review_id": r.review_id,
            "memory_id": r.memory_id,
            "status": r.status,
            "reviewer": r.reviewer,
            "comment": r.comment,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/api/v1/memory/reviews/{review_id}/approve", dependencies=[Depends(verify_write_access)])
def approve_review(review_id: str, reviewer: str = "Human Reviewer", db: Session = Depends(get_db)):
    rev = db.get(MemoryReview, review_id)
    if not rev:
        raise HTTPException(status_code=404, detail="Review not found.")
    rev.status = "approved"
    rev.reviewer = reviewer
    rev.decided_at = datetime.now(timezone.utc)
    rec = db.get(MemoryRecord, rev.memory_id)
    if rec:
        rec.verification_status = VerificationStatus.VERIFIED.value
    db.commit()
    return {"review_id": review_id, "status": "approved"}


@router.post("/api/v1/memory/reviews/{review_id}/reject", dependencies=[Depends(verify_write_access)])
def reject_review(review_id: str, reviewer: str = "Human Reviewer", db: Session = Depends(get_db)):
    rev = db.get(MemoryReview, review_id)
    if not rev:
        raise HTTPException(status_code=404, detail="Review not found.")
    rev.status = "rejected"
    rev.reviewer = reviewer
    rev.decided_at = datetime.now(timezone.utc)
    rec = db.get(MemoryRecord, rev.memory_id)
    if rec:
        rec.verification_status = VerificationStatus.REJECTED.value
    db.commit()
    return {"review_id": review_id, "status": "rejected"}


@router.get("/api/v1/memory/audit")
def list_audit_logs(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.scalars(select(MemoryAccessLog).order_by(MemoryAccessLog.created_at.desc()).limit(limit)).all()
    return [
        {
            "id": r.id,
            "memory_id": r.memory_id,
            "caller_agent_id": r.caller_agent_id,
            "action": r.action,
            "allowed": r.allowed,
            "reason": r.reason,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/api/v1/memory/ingestion/jobs")
def list_ingestion_jobs(db: Session = Depends(get_db)):
    rows = db.scalars(select(MemoryIngestionJob).order_by(MemoryIngestionJob.created_at.desc())).all()
    return [
        {
            "job_id": r.job_id,
            "execution_id": r.execution_id,
            "status": r.status,
            "records_created": r.records_created,
            "duplicates_skipped": r.duplicates_skipped,
            "conflicts_flagged": r.conflicts_flagged,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/api/v1/memory/ingest", dependencies=[Depends(verify_write_access)])
def ingest_execution(execution_id: str = Query(...), db: Session = Depends(get_db)):
    try:
        job = memory_service.ingest_execution(db, execution_id)
        return {
            "job_id": job.job_id,
            "execution_id": job.execution_id,
            "status": job.status,
            "records_created": job.records_created,
            "duplicates_skipped": job.duplicates_skipped,
            "conflicts_flagged": job.conflicts_flagged,
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/memory/search", response_model=list[RankedMemoryOut])
@router.post("/api/v1/memory/retrieve", response_model=list[RankedMemoryOut])
def search_memories(payload: MemorySearchRequest, db: Session = Depends(get_db)) -> list[RankedMemoryOut]:
    results = memory_service.search_memories(db, payload)
    query_ref = hashlib.sha256(payload.query.encode("utf-8")).hexdigest()[:20]
    evidence_service.record(
        db,
        module_id="module_3",
        component_id="memory_retrieval",
        operation_type="memory_retrieval",
        event_type="memory.retrieved",
        actual_outcome=f"returned {len(results)} permitted memory references",
        validation_status="completed",
        execution_id=payload.execution_id,
        agent_id=payload.caller_agent_id,
        input_reference=f"query-sha256:{query_ref}",
        output_reference=f"memory-results:{query_ref}",
        resource_usage={"retrieved_count": len(results), "limit": payload.limit},
        metadata={"mode": payload.mode, "memory_references": [item.memory.memory_id for item in results], "ranking_scores": [item.score for item in results]},
    )
    db.commit()
    return results


@router.post("/api/v1/memory/consolidate", dependencies=[Depends(verify_write_access)])
def consolidate_memories(db: Session = Depends(get_db)):
    archived = memory_service.run_retention_policy(db)
    reindexed = reindex_all_embeddings(db)
    return {"expired_archived": archived, "reindexed_records": reindexed}


@router.post("/api/v1/memory/evaluate")
def evaluate_memory_retrieval(queries: list[dict], db: Session = Depends(get_db)):
    return memory_service.evaluate_retrieval(db, queries)


@router.get("/api/v1/memory/{memory_id}", response_model=MemoryRecordOut)
def get_memory(
    memory_id: str,
    caller_agent_id: str | None = None,
    caller_user_id: str | None = None,
    execution_id: str | None = None,
    db: Session = Depends(get_db),
) -> MemoryRecordOut:
    rec = db.get(MemoryRecord, memory_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Memory not found.")
    if not memory_service.check_access(db, rec, caller_agent_id, caller_user_id, execution_id, "read"):
        db.commit()
        raise HTTPException(status_code=403, detail="Access denied for this memory visibility scope.")
    db.commit()
    return _record_to_out(rec)


@router.put("/api/v1/memory/{memory_id}", response_model=MemoryRecordOut, dependencies=[Depends(verify_write_access)])
def update_memory(memory_id: str, payload: MemoryUpdateRequest, db: Session = Depends(get_db)) -> MemoryRecordOut:
    updated = memory_service.update_memory(db, memory_id, payload)
    if not updated:
        raise HTTPException(status_code=404, detail="Memory not found.")
    return updated


@router.post("/api/v1/memory/{memory_id}/archive", dependencies=[Depends(verify_write_access)])
def archive_memory(memory_id: str, db: Session = Depends(get_db)):
    rec = db.get(MemoryRecord, memory_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Memory not found.")
    rec.is_archived = True
    db.commit()
    return {"memory_id": memory_id, "is_archived": True}


@router.delete("/api/v1/memory/{memory_id}", status_code=204, dependencies=[Depends(verify_write_access)])
def delete_memory(memory_id: str, db: Session = Depends(get_db)):
    rec = db.get(MemoryRecord, memory_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Memory not found.")
    db.delete(rec)
    db.commit()
    return None


@router.post("/api/v1/knowledge/entities", response_model=KnowledgeEntityOut, status_code=201, dependencies=[Depends(verify_write_access)])
def create_entity(payload: KnowledgeEntityCreate, db: Session = Depends(get_db)) -> KnowledgeEntityOut:
    return memory_service.create_entity(db, payload)


@router.post("/api/v1/knowledge/relationships", response_model=KnowledgeRelationshipOut, status_code=201, dependencies=[Depends(verify_write_access)])
def create_relationship(payload: KnowledgeRelationshipCreate, db: Session = Depends(get_db)) -> KnowledgeRelationshipOut:
    return memory_service.create_relationship(db, payload)


@router.get("/api/v1/knowledge/graph")
def get_knowledge_graph(db: Session = Depends(get_db)):
    entities = db.scalars(select(KnowledgeEntity)).all()
    rels = db.scalars(select(KnowledgeRelationship)).all()
    return {
        "entities": [
            {
                "entity_id": e.entity_id,
                "entity_type": e.entity_type,
                "name": e.name,
                "description": e.description,
            }
            for e in entities
        ],
        "relationships": [
            {
                "relationship_id": r.relationship_id,
                "source_entity_id": r.source_entity_id,
                "relationship_type": r.relationship_type,
                "target_entity_id": r.target_entity_id,
                "confidence": r.confidence,
            }
            for r in rels
        ],
    }
