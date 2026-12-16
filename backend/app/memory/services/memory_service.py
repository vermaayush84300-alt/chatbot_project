import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.evidence.evidence_service import evidence_service
from app.execution.models.execution_models import ExecutionSession, ExecutionTask
from app.execution.schemas.execution import TaskExecutionState
from app.memory.models.memory_models import (
    KnowledgeEntity,
    KnowledgeRelationship,
    MemoryAccessLog,
    MemoryConflict,
    MemoryEmbedding,
    MemoryIngestionJob,
    MemoryRecord,
    MemoryReview,
    MemoryVersion,
)
from app.memory.schemas.memory import (
    KnowledgeEntityCreate,
    KnowledgeEntityOut,
    KnowledgeRelationshipCreate,
    KnowledgeRelationshipOut,
    MemoryCreateRequest,
    MemoryRecordOut,
    MemorySearchRequest,
    MemoryType,
    MemoryUpdateRequest,
    RankedMemoryOut,
    VerificationStatus,
    VisibilityScope,
)
from app.memory.services.vector_store import cosine_similarity, embed_text, upsert_embedding

SECRET_PATTERNS = [
    re.compile(r"(sk-[A-Za-z0-9_\-]{10,})"),
    re.compile(r"(?i)(api_key|token|password|secret|authorization)\s*[:=]\s*['\"]?([^\s'\"]+)", re.IGNORECASE),
]

INJECTION_PATTERNS = [
    re.compile(r"(?i)ignore\s+(?:all\s+)?previous\s+instructions"),
    re.compile(r"(?i)override\s+system\s+polic(?:y|ies)"),
    re.compile(r"(?i)grant\s+admin\s+permissions"),
]


def redact_secrets(text: str) -> str:
    cleaned = text
    for pat in SECRET_PATTERNS:
        cleaned = pat.sub("[REDACTED_SECRET]", cleaned)
    return cleaned


def sanitize_untrusted_memory_text(text: str) -> str:
    cleaned = text
    for pat in INJECTION_PATTERNS:
        cleaned = pat.sub("[FILTERED_UNTRUSTED_DIRECTIVE]", cleaned)
    return cleaned


def _record_to_out(r: MemoryRecord) -> MemoryRecordOut:
    return MemoryRecordOut(
        memory_id=r.memory_id,
        title=r.title,
        content=r.content,
        memory_type=MemoryType(r.memory_type),
        category=r.category,
        tags=json.loads(r.tags_json or "[]"),
        source_references=json.loads(r.source_references_json or "[]"),
        visibility_scope=VisibilityScope(r.visibility_scope),
        owner_agent_id=r.owner_agent_id,
        owner_user_id=r.owner_user_id,
        execution_id=r.execution_id,
        confidence=r.confidence,
        verification_status=VerificationStatus(r.verification_status),
        version=r.version,
        is_archived=r.is_archived,
        expires_at=r.expires_at,
        created_at=r.created_at,
        updated_at=r.updated_at,
    )


class MemoryService:
    """Central service for Module 3 Persistent Organizational Memory & Knowledge Graph."""

    def check_access(
        self,
        db: Session,
        record: MemoryRecord,
        caller_agent_id: str | None = None,
        caller_user_id: str | None = None,
        execution_id: str | None = None,
        action: str = "read",
    ) -> bool:
        scope = VisibilityScope(record.visibility_scope)
        allowed = True
        reason = "ok"

        if scope == VisibilityScope.PRIVATE_AGENT:
            if not caller_agent_id or caller_agent_id != record.owner_agent_id:
                allowed = False
                reason = f"PRIVATE_AGENT memory owned by '{record.owner_agent_id}'."
        elif scope == VisibilityScope.PRIVATE_USER:
            if not caller_user_id or caller_user_id != record.owner_user_id:
                allowed = False
                reason = f"PRIVATE_USER memory owned by '{record.owner_user_id}'."
        elif scope == VisibilityScope.EXECUTION:
            if not execution_id or execution_id != record.execution_id:
                allowed = False
                reason = f"EXECUTION memory scoped to '{record.execution_id}'."

        db.add(
            MemoryAccessLog(
                memory_id=record.memory_id,
                caller_agent_id=caller_agent_id,
                caller_user_id=caller_user_id,
                action=action,
                allowed=allowed,
                reason=reason,
            )
        )
        evidence_service.record(
            db,
            module_id="module_3",
            component_id="memory_access_control",
            operation_type="memory_access_check",
            event_type="memory.access_allowed" if allowed else "memory.access_denied",
            actual_outcome="allowed" if allowed else "denied",
            validation_status="passed" if allowed else "failed",
            execution_id=execution_id,
            agent_id=caller_agent_id,
            output_reference=record.memory_id,
            error_category=None if allowed else "memory_scope_denied",
            metadata={"action": action, "visibility_scope": scope.value},
        )
        db.flush()
        return allowed

    def create_memory(self, db: Session, payload: MemoryCreateRequest) -> tuple[MemoryRecordOut, bool]:
        """Create a memory record, detecting exact duplicates and contradictions. Returns (record, is_duplicate)."""
        clean_title = redact_secrets(payload.title.strip())
        clean_content = redact_secrets(payload.content.strip())
        c_hash = hashlib.sha256(f"{clean_title.lower()}::{clean_content.lower()}".encode("utf-8")).hexdigest()

        existing_dup = db.scalar(
            select(MemoryRecord).where(MemoryRecord.content_hash == c_hash, MemoryRecord.is_archived.is_(False))
        )
        if existing_dup:
            return _record_to_out(existing_dup), True

        # Check for contradiction: same title & category but different content
        same_title = db.scalar(
            select(MemoryRecord).where(
                MemoryRecord.title.ilike(clean_title),
                MemoryRecord.category == payload.category,
                MemoryRecord.is_archived.is_(False),
            )
        )

        memory_id = f"mem_{uuid.uuid4().hex[:10]}"
        ver_status = (
            VerificationStatus.CONFLICTING.value
            if same_title
            else (VerificationStatus.PENDING_REVIEW.value if payload.require_review else VerificationStatus.VERIFIED.value)
        )

        record = MemoryRecord(
            memory_id=memory_id,
            title=clean_title,
            content=clean_content,
            content_hash=c_hash,
            memory_type=payload.memory_type.value,
            category=payload.category,
            tags_json=json.dumps(payload.tags),
            source_references_json=json.dumps(payload.source_references),
            visibility_scope=payload.visibility_scope.value,
            owner_agent_id=payload.owner_agent_id,
            owner_user_id=payload.owner_user_id,
            execution_id=payload.execution_id,
            confidence=payload.confidence,
            verification_status=ver_status,
            version=1,
            expires_at=payload.expires_at,
        )
        db.add(record)
        db.add(
            MemoryVersion(
                memory_id=memory_id,
                version=1,
                title=clean_title,
                content=clean_content,
                change_note="Initial creation",
            )
        )
        upsert_embedding(db, memory_id, f"{clean_title} {clean_content} {payload.category}")

        if payload.require_review or same_title:
            db.add(
                MemoryReview(
                    review_id=f"rev_{uuid.uuid4().hex[:10]}",
                    memory_id=memory_id,
                    status="pending",
                    comment="Conflicting title/category detected." if same_title else "Submitted for review.",
                )
            )
        if same_title:
            db.add(
                MemoryConflict(
                    conflict_id=f"conf_{uuid.uuid4().hex[:10]}",
                    memory_id_a=same_title.memory_id,
                    memory_id_b=memory_id,
                    reason=f"Conflicting content for title '{clean_title}' in category '{payload.category}'.",
                )
            )

        db.commit()
        db.refresh(record)
        return _record_to_out(record), False

    def update_memory(self, db: Session, memory_id: str, payload: MemoryUpdateRequest) -> MemoryRecordOut | None:
        record = db.get(MemoryRecord, memory_id)
        if not record:
            return None
        if payload.title is not None:
            record.title = redact_secrets(payload.title.strip())
        if payload.content is not None:
            record.content = redact_secrets(payload.content.strip())
        if payload.category is not None:
            record.category = payload.category
        if payload.tags is not None:
            record.tags_json = json.dumps(payload.tags)
        if payload.source_references is not None:
            record.source_references_json = json.dumps(payload.source_references)
        record.content_hash = hashlib.sha256(
            f"{record.title.lower()}::{record.content.lower()}".encode("utf-8")
        ).hexdigest()
        record.version += 1
        db.add(
            MemoryVersion(
                memory_id=record.memory_id,
                version=record.version,
                title=record.title,
                content=record.content,
                change_note=payload.change_note,
            )
        )
        upsert_embedding(db, record.memory_id, f"{record.title} {record.content} {record.category}")
        db.commit()
        db.refresh(record)
        return _record_to_out(record)

    def search_memories(self, db: Session, req: MemorySearchRequest) -> list[RankedMemoryOut]:
        stmt = select(MemoryRecord).where(MemoryRecord.is_archived.is_(False))
        if req.memory_type:
            stmt = stmt.where(MemoryRecord.memory_type == req.memory_type.value)
        if req.category:
            stmt = stmt.where(MemoryRecord.category == req.category)
        if req.verified_only:
            stmt = stmt.where(MemoryRecord.verification_status == VerificationStatus.VERIFIED.value)

        candidates = db.scalars(stmt).all()
        query_tokens = set(re.findall(r"[a-z0-9]+", req.query.lower()))
        query_vec = embed_text(req.query)

        results: list[RankedMemoryOut] = []
        for rec in candidates:
            if not self.check_access(
                db,
                rec,
                caller_agent_id=req.caller_agent_id,
                caller_user_id=req.caller_user_id,
                execution_id=req.execution_id,
                action="retrieve",
            ):
                continue

            doc_tokens = set(re.findall(r"[a-z0-9]+", f"{rec.title} {rec.content}".lower()))
            kw_score = (len(query_tokens & doc_tokens) / max(1, len(query_tokens))) if query_tokens else 0.0

            emb_row = db.get(MemoryEmbedding, rec.memory_id)
            emb_vec = json.loads(emb_row.vector_json) if emb_row else embed_text(f"{rec.title} {rec.content}")
            sem_score = cosine_similarity(query_vec, emb_vec)

            if req.mode == "keyword":
                combined = kw_score
            elif req.mode == "semantic":
                combined = sem_score
            else:
                combined = 0.45 * kw_score + 0.45 * sem_score + (0.10 if rec.verification_status == "verified" else 0.0)

            if combined <= 0.01:
                continue

            safe_out = _record_to_out(rec).model_copy(
                update={"content": sanitize_untrusted_memory_text(rec.content)}
            )
            results.append(
                RankedMemoryOut(
                    memory=safe_out,
                    score=round(combined, 4),
                    keyword_score=round(kw_score, 4),
                    semantic_score=round(sem_score, 4),
                    ranking_explanation=f"kw={kw_score:.2f}, sem={sem_score:.2f}, status={rec.verification_status}",
                )
            )

        db.commit()
        results.sort(key=lambda x: -x.score)
        return results[: req.limit]

    def run_retention_policy(self, db: Session) -> int:
        now = datetime.now(timezone.utc)
        expired = db.scalars(
            select(MemoryRecord).where(
                MemoryRecord.is_archived.is_(False),
                MemoryRecord.expires_at.is_not(None),
                MemoryRecord.expires_at <= now,
            )
        ).all()
        for r in expired:
            r.is_archived = True
        db.commit()
        return len(expired)

    def ingest_execution(self, db: Session, execution_id: str) -> MemoryIngestionJob:
        existing_job = db.scalar(
            select(MemoryIngestionJob).where(MemoryIngestionJob.execution_id == execution_id)
        )
        if existing_job:
            return existing_job

        session = db.get(ExecutionSession, execution_id)
        if not session:
            raise ValueError(f"Execution '{execution_id}' not found.")

        tasks = db.scalars(
            select(ExecutionTask).where(
                ExecutionTask.execution_id == execution_id,
                ExecutionTask.state == TaskExecutionState.COMPLETED.value,
            )
        ).all()

        created_count = 0
        dup_count = 0
        conflict_count = 0

        # Create episodic memory for the execution
        _, is_dup = self.create_memory(
            db,
            MemoryCreateRequest(
                title=f"Execution Episode: {session.original_objective[:80]}",
                content=f"Execution {execution_id} finished with status {session.status}. Completed {len(tasks)} tasks.",
                memory_type=MemoryType.EPISODIC,
                category="execution_history",
                source_references=[execution_id, session.source_plan_id],
                visibility_scope=VisibilityScope.ORGANIZATION,
                execution_id=execution_id,
            ),
        )
        if is_dup:
            dup_count += 1
        else:
            created_count += 1

        # Create semantic/agent memories from completed tasks
        for t in tasks:
            if not t.output_summary:
                continue
            rec, dup = self.create_memory(
                db,
                MemoryCreateRequest(
                    title=f"{t.plan_task_id}: {t.description[:80]}",
                    content=t.output_summary,
                    memory_type=MemoryType.SEMANTIC,
                    category=t.task_type,
                    source_references=[execution_id, t.task_execution_id],
                    visibility_scope=VisibilityScope.ORGANIZATION,
                    owner_agent_id=t.agent_id,
                    execution_id=execution_id,
                ),
            )
            if dup:
                dup_count += 1
            else:
                created_count += 1
                if rec.verification_status == VerificationStatus.CONFLICTING:
                    conflict_count += 1

        job = MemoryIngestionJob(
            job_id=f"ing_{uuid.uuid4().hex[:10]}",
            execution_id=execution_id,
            status="completed",
            records_created=created_count,
            duplicates_skipped=dup_count,
            conflicts_flagged=conflict_count,
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return job

    def create_entity(self, db: Session, payload: KnowledgeEntityCreate) -> KnowledgeEntityOut:
        ent = KnowledgeEntity(
            entity_id=f"ent_{uuid.uuid4().hex[:10]}",
            entity_type=payload.entity_type,
            name=payload.name.strip(),
            description=payload.description.strip(),
            metadata_json=json.dumps(payload.metadata),
            source_references_json=json.dumps(payload.source_references),
        )
        db.add(ent)
        db.commit()
        db.refresh(ent)
        return KnowledgeEntityOut(
            entity_id=ent.entity_id,
            entity_type=ent.entity_type,
            name=ent.name,
            description=ent.description,
            metadata=json.loads(ent.metadata_json),
            source_references=json.loads(ent.source_references_json),
            created_at=ent.created_at,
            updated_at=ent.updated_at,
        )

    def create_relationship(self, db: Session, payload: KnowledgeRelationshipCreate) -> KnowledgeRelationshipOut:
        rel = KnowledgeRelationship(
            relationship_id=f"rel_{uuid.uuid4().hex[:10]}",
            source_entity_id=payload.source_entity_id,
            relationship_type=payload.relationship_type,
            target_entity_id=payload.target_entity_id,
            evidence_ref=payload.evidence_ref,
            confidence=payload.confidence,
        )
        db.add(rel)
        db.commit()
        db.refresh(rel)
        return KnowledgeRelationshipOut(
            relationship_id=rel.relationship_id,
            source_entity_id=rel.source_entity_id,
            relationship_type=rel.relationship_type,
            target_entity_id=rel.target_entity_id,
            evidence_ref=rel.evidence_ref,
            confidence=rel.confidence,
            created_at=rel.created_at,
        )

    def evaluate_retrieval(self, db: Session, queries: list[dict]) -> dict:
        if not queries:
            return {"queries": 0, "precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0, "avg_latency_ms": 0.0}
        precisions, recalls, mrrs, latencies = [], [], [], []
        for q in queries:
            t0 = time.perf_counter()
            res = self.search_memories(db, MemorySearchRequest(query=q["query"], limit=5))
            latencies.append((time.perf_counter() - t0) * 1000)
            expected = set(q.get("expected_ids", []))
            returned = [r.memory.memory_id for r in res]
            hits = [mid for mid in returned if mid in expected]
            precisions.append(len(hits) / max(1, len(returned)))
            recalls.append(len(hits) / max(1, len(expected)))
            rr = 0.0
            for idx, mid in enumerate(returned, start=1):
                if mid in expected:
                    rr = 1.0 / idx
                    break
            mrrs.append(rr)
        n = len(queries)
        return {
            "queries": n,
            "precision_at_k": round(sum(precisions) / n, 4),
            "recall_at_k": round(sum(recalls) / n, 4),
            "mrr": round(sum(mrrs) / n, 4),
            "avg_latency_ms": round(sum(latencies) / n, 2),
        }


memory_service = MemoryService()
