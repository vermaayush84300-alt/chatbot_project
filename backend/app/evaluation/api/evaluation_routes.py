import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.chief_of_staff import verify_write_access
from app.database.db import get_db
from app.evidence.evidence_models import EvidenceRecord
from app.evaluation.models.eval_models import (
    AgentEvaluation,
    Benchmark,
    DeploymentRecord,
    Experiment,
    FailureRecord,
    ImprovementRecommendation,
    PromptVersion,
    UserFeedback,
)
from app.evaluation.schemas.eval import (
    ApprovalDecision,
    BenchmarkCreateRequest,
    ExperimentCreateRequest,
    FeedbackCreateRequest,
    PromptVersionCreateRequest,
    RecommendationCreateRequest,
)
from app.evaluation.services.evaluation_service import evaluation_service
from app.execution.models.execution_models import ExecutionSession

router = APIRouter(tags=["Module 5 - Evaluation & Self-Improvement"])


@router.get("/api/v1/evaluations/evidence")
def quality_evidence(db: Session = Depends(get_db)):
    """Live Module 1–4 evidence inventory for the Module 5 quality workspace."""
    expected_modules = ["module_1", "module_2", "module_3", "module_4"]
    grouped = db.execute(
        select(
            EvidenceRecord.module_id,
            func.count(EvidenceRecord.evidence_id),
            func.count(func.distinct(EvidenceRecord.component_id)),
        ).group_by(EvidenceRecord.module_id)
    ).all()
    totals = {module: {"events": int(events), "components": int(components)} for module, events, components in grouped}
    failure_count = int(
        db.scalar(
            select(func.count(EvidenceRecord.evidence_id)).where(
                EvidenceRecord.validation_status.in_(["failed", "invalid", "error"])
            )
        ) or 0
    )
    rows = db.scalars(select(EvidenceRecord).order_by(EvidenceRecord.created_at.desc()).limit(25)).all()
    return {
        "contract_version": "1.0",
        "total_events": sum(row["events"] for row in totals.values()),
        "failed_events": failure_count,
        "modules": [
            {"module_id": module, "event_count": totals.get(module, {}).get("events", 0), "component_count": totals.get(module, {}).get("components", 0)}
            for module in expected_modules
        ],
        "recent": [
            {
                "evidence_id": row.evidence_id,
                "module_id": row.module_id,
                "component_id": row.component_id,
                "operation_type": row.operation_type,
                "event_type": row.event_type,
                "validation_status": row.validation_status,
                "actual_outcome": row.actual_outcome,
                "execution_id": row.execution_id,
                "task_id": row.task_id,
                "agent_id": row.agent_id,
                "correlation_id": row.correlation_id,
                "timestamp": row.created_at,
            }
            for row in rows
        ],
    }


@router.get("/api/v1/evaluations/analytics")
def evaluation_analytics(db: Session = Depends(get_db)):
    total_execs = int(db.scalar(select(func.count(ExecutionSession.execution_id))) or 0)
    total_evals = int(db.scalar(select(func.count(AgentEvaluation.evaluation_id))) or 0)
    total_benchmarks = int(db.scalar(select(func.count(Benchmark.benchmark_id))) or 0)
    total_feedback = int(db.scalar(select(func.count(UserFeedback.feedback_id))) or 0)
    open_failures = int(db.scalar(select(func.count(FailureRecord.failure_id)).where(FailureRecord.resolved.is_(False))) or 0)
    pending_recs = int(
        db.scalar(select(func.count(ImprovementRecommendation.recommendation_id)).where(ImprovementRecommendation.status == "APPROVAL_PENDING"))
        or 0
    )
    return {
        "total_executions": total_execs,
        "total_agent_evaluations": total_evals,
        "total_benchmarks": total_benchmarks,
        "total_feedback": total_feedback,
        "open_failures": open_failures,
        "pending_improvements": pending_recs,
    }


@router.get("/api/v1/evaluation/agents/{agent_id}")
def evaluate_agent_endpoint(agent_id: str, db: Session = Depends(get_db)):
    ev = evaluation_service.evaluate_agent(db, agent_id)
    return {
        "evaluation_id": ev.evaluation_id,
        "agent_id": ev.agent_id,
        "assigned_tasks": ev.assigned_tasks,
        "completed_tasks": ev.completed_tasks,
        "failed_tasks": ev.failed_tasks,
        "avg_duration_ms": ev.avg_duration_ms,
        "retry_count": ev.retry_count,
        "tool_call_count": ev.tool_call_count,
        "completion_rate": ev.completion_rate,
        "notes": ev.notes,
    }


@router.get("/api/v1/evaluations")
def list_evaluations(db: Session = Depends(get_db)):
    rows = db.scalars(select(AgentEvaluation).order_by(AgentEvaluation.created_at.desc()).limit(50)).all()
    return [
        {
            "evaluation_id": r.evaluation_id,
            "agent_id": r.agent_id,
            "completion_rate": r.completion_rate,
            "assigned_tasks": r.assigned_tasks,
            "completed_tasks": r.completed_tasks,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/api/v1/feedback", status_code=201, dependencies=[Depends(verify_write_access)])
def submit_feedback(payload: FeedbackCreateRequest, db: Session = Depends(get_db)):
    fb, is_dup = evaluation_service.collect_feedback(db, payload)
    return {"feedback_id": fb.feedback_id, "duplicate": is_dup, "rating": fb.rating}


@router.get("/api/v1/feedback")
def list_feedback(db: Session = Depends(get_db)):
    rows = db.scalars(select(UserFeedback).order_by(UserFeedback.created_at.desc()).limit(50)).all()
    return [
        {
            "feedback_id": r.feedback_id,
            "agent_id": r.agent_id,
            "rating": r.rating,
            "category": r.category,
            "comment": r.comment,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/api/v1/failures/analyze", dependencies=[Depends(verify_write_access)])
def analyze_failures_endpoint(execution_id: str | None = None, db: Session = Depends(get_db)):
    created = evaluation_service.analyze_failures(db, execution_id)
    return {"analyzed_count": len(created)}


@router.get("/api/v1/failures")
def list_failures(db: Session = Depends(get_db)):
    rows = db.scalars(select(FailureRecord).order_by(FailureRecord.created_at.desc()).limit(50)).all()
    return [
        {
            "failure_id": r.failure_id,
            "execution_id": r.execution_id,
            "task_id": r.task_id,
            "category": r.category,
            "verified_cause": r.verified_cause,
            "recommended_action": r.recommended_action,
            "resolved": r.resolved,
        }
        for r in rows
    ]


@router.post("/api/v1/benchmarks", status_code=201, dependencies=[Depends(verify_write_access)])
def create_benchmark(payload: BenchmarkCreateRequest, db: Session = Depends(get_db)):
    bm = evaluation_service.create_benchmark(db, payload)
    return {"benchmark_id": bm.benchmark_id, "name": bm.name, "category": bm.category}


@router.get("/api/v1/benchmarks")
def list_benchmarks(db: Session = Depends(get_db)):
    rows = db.scalars(select(Benchmark).order_by(Benchmark.created_at.desc())).all()
    return [{"benchmark_id": r.benchmark_id, "name": r.name, "category": r.category, "difficulty": r.difficulty} for r in rows]


@router.post("/api/v1/benchmarks/{benchmark_id}/run", dependencies=[Depends(verify_write_access)])
def run_benchmark(benchmark_id: str, db: Session = Depends(get_db)):
    try:
        run = evaluation_service.run_benchmark(db, benchmark_id)
        return {
            "run_id": run.run_id,
            "benchmark_id": run.benchmark_id,
            "passed": run.passed,
            "dag_valid": run.dag_valid,
            "agent_match_rate": run.agent_match_rate,
            "duration_ms": run.duration_ms,
        }
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/prompts", status_code=201, dependencies=[Depends(verify_write_access)])
def create_prompt_version(payload: PromptVersionCreateRequest, db: Session = Depends(get_db)):
    pv = evaluation_service.create_prompt_version(db, payload)
    return {"prompt_id": pv.prompt_id, "agent_id": pv.agent_id, "version_label": pv.version_label}


@router.post("/api/v1/experiments", status_code=201, dependencies=[Depends(verify_write_access)])
def create_experiment(payload: ExperimentCreateRequest, db: Session = Depends(get_db)):
    exp = evaluation_service.create_experiment(db, payload)
    return {"experiment_id": exp.experiment_id, "status": exp.status}


@router.post("/api/v1/experiments/{experiment_id}/run", dependencies=[Depends(verify_write_access)])
def run_experiment(experiment_id: str, db: Session = Depends(get_db)):
    try:
        exp = evaluation_service.run_experiment(db, experiment_id)
        return {"experiment_id": exp.experiment_id, "status": exp.status, "results": json.loads(exp.results_json)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/optimization/recommend", status_code=201, dependencies=[Depends(verify_write_access)])
def recommend_improvement(payload: RecommendationCreateRequest, db: Session = Depends(get_db)):
    rec = evaluation_service.recommend_improvement(db, payload)
    return {"recommendation_id": rec.recommendation_id, "status": rec.status}


@router.get("/api/v1/optimization/recommendations")
def list_recommendations(db: Session = Depends(get_db)):
    rows = db.scalars(select(ImprovementRecommendation).order_by(ImprovementRecommendation.created_at.desc())).all()
    return [
        {
            "recommendation_id": r.recommendation_id,
            "target_component": r.target_component,
            "problem": r.problem,
            "expected_benefit": r.expected_benefit,
            "status": r.status,
            "regression_passed": r.regression_passed,
        }
        for r in rows
    ]


@router.post("/api/v1/improvements/{rec_id}/approve", dependencies=[Depends(verify_write_access)])
def approve_improvement(rec_id: str, payload: ApprovalDecision | None = None, db: Session = Depends(get_db)):
    try:
        rec = evaluation_service.approve_recommendation(db, rec_id, payload or ApprovalDecision())
        return {"recommendation_id": rec.recommendation_id, "status": rec.status}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/improvements/{rec_id}/reject", dependencies=[Depends(verify_write_access)])
def reject_improvement(rec_id: str, payload: ApprovalDecision, db: Session = Depends(get_db)):
    try:
        rec = evaluation_service.reject_recommendation(db, rec_id, payload)
        return {"recommendation_id": rec.recommendation_id, "status": rec.status}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/v1/improvements/{rec_id}/deploy", dependencies=[Depends(verify_write_access)])
def deploy_improvement(rec_id: str, db: Session = Depends(get_db)):
    try:
        dep = evaluation_service.deploy_recommendation(db, rec_id)
        return {"deployment_id": dep.deployment_id, "status": dep.status}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/api/v1/deployments/{deployment_id}/rollback", dependencies=[Depends(verify_write_access)])
def rollback_deployment(deployment_id: str, reason: str = Query(default="Regression detected"), db: Session = Depends(get_db)):
    try:
        rb = evaluation_service.rollback_deployment(db, deployment_id, reason)
        return {"rollback_id": rb.rollback_id, "deployment_id": rb.deployment_id, "restored_config": json.loads(rb.restored_config_json)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
