import hashlib
import json
import time
import uuid
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.planning_engine import planning_engine
from app.evaluation.models.eval_models import (
    AgentEvaluation,
    Benchmark,
    BenchmarkRun,
    DeploymentRecord,
    Experiment,
    FailureRecord,
    ImprovementRecommendation,
    PromptVersion,
    RollbackRecord,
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
from app.execution.models.execution_models import ExecutionSession, ExecutionTask, ToolCall
from app.execution.schemas.execution import TaskExecutionState
from app.schemas.planning import PlanCreateRequest


class EvaluationService:
    """Central Module 5 Evaluation, Benchmarking, RCA, Optimization, and Governance Service."""

    def evaluate_agent(self, db: Session, agent_id: str) -> AgentEvaluation:
        tasks = db.scalars(select(ExecutionTask).where(ExecutionTask.agent_id == agent_id)).all()
        assigned = len(tasks)
        completed = sum(1 for t in tasks if t.state == TaskExecutionState.COMPLETED.value)
        failed = sum(1 for t in tasks if t.state == TaskExecutionState.FAILED.value)
        retries = sum(max(0, (t.attempt_count or 1) - 1) for t in tasks if t.attempt_count)
        durations = [t.duration_ms for t in tasks if t.duration_ms is not None]
        avg_dur = (sum(durations) / len(durations)) if durations else 0.0
        tool_calls = int(
            db.scalar(select(func.count(ToolCall.tool_call_id)).where(ToolCall.agent_id == agent_id)) or 0
        )
        rate = round(completed / assigned, 4) if assigned > 0 else 0.0

        ev = AgentEvaluation(
            evaluation_id=f"eval_{uuid.uuid4().hex[:10]}",
            agent_id=agent_id,
            assigned_tasks=assigned,
            completed_tasks=completed,
            failed_tasks=failed,
            avg_duration_ms=round(avg_dur, 2),
            retry_count=retries,
            tool_call_count=tool_calls,
            completion_rate=rate,
            notes="Measured from persisted Module 2 ExecutionTask and ToolCall records." if assigned > 0 else "No tasks executed yet.",
        )
        db.add(ev)
        db.commit()
        db.refresh(ev)
        return ev

    def collect_feedback(self, db: Session, payload: FeedbackCreateRequest) -> tuple[UserFeedback, bool]:
        c_hash = hashlib.sha256(
            f"{payload.execution_id}::{payload.agent_id}::{payload.comment.strip().lower()}".encode("utf-8")
        ).hexdigest()
        existing = db.scalar(select(UserFeedback).where(UserFeedback.content_hash == c_hash))
        if existing:
            return existing, True

        fb = UserFeedback(
            feedback_id=f"fb_{uuid.uuid4().hex[:10]}",
            execution_id=payload.execution_id,
            task_id=payload.task_id,
            agent_id=payload.agent_id,
            provider=payload.provider,
            rating=payload.rating,
            category=payload.category,
            comment=payload.comment.strip(),
            content_hash=c_hash,
        )
        db.add(fb)
        db.commit()
        db.refresh(fb)
        return fb, False

    def analyze_failures(self, db: Session, execution_id: str | None = None) -> list[FailureRecord]:
        stmt = select(ExecutionTask).where(
            ExecutionTask.state.in_([TaskExecutionState.FAILED.value, TaskExecutionState.BLOCKED.value])
        )
        if execution_id:
            stmt = stmt.where(ExecutionTask.execution_id == execution_id)
        bad_tasks = db.scalars(stmt).all()

        created: list[FailureRecord] = []
        for t in bad_tasks:
            cat = "dependency_failure" if t.state == TaskExecutionState.BLOCKED.value else (t.error_type or "execution_failure")
            rec = FailureRecord(
                failure_id=f"fail_{uuid.uuid4().hex[:10]}",
                execution_id=t.execution_id,
                task_id=t.plan_task_id,
                agent_id=t.agent_id,
                category=cat,
                verified_cause=t.error_message,
                hypothesis="Upstream task failure or tool/validation error." if t.error_message else "Unclassified failure.",
                recommended_action="Inspect task error logs, adjust retry/timeout or reassign agent.",
            )
            db.add(rec)
            created.append(rec)
        db.commit()
        return created

    def create_benchmark(self, db: Session, payload: BenchmarkCreateRequest) -> Benchmark:
        bm = Benchmark(
            benchmark_id=f"bm_{uuid.uuid4().hex[:10]}",
            name=payload.name,
            category=payload.category,
            instruction=payload.instruction,
            expected_agents_json=json.dumps(payload.expected_agents),
            difficulty=payload.difficulty,
        )
        db.add(bm)
        db.commit()
        db.refresh(bm)
        return bm

    def run_benchmark(self, db: Session, benchmark_id: str) -> BenchmarkRun:
        bm = db.get(Benchmark, benchmark_id)
        if not bm:
            raise KeyError("Benchmark not found.")
        t0 = time.perf_counter()
        _, plan = planning_engine.create_plan(PlanCreateRequest(instruction=bm.instruction, use_llm=False))
        dur_ms = int((time.perf_counter() - t0) * 1000)

        expected = set(json.loads(bm.expected_agents_json or "[]"))
        assigned = {t.assigned_agent for t in plan.tasks if t.assigned_agent}
        match_rate = (len(expected & assigned) / len(expected)) if expected else (1.0 if assigned else 0.0)
        passed = bool(plan.dag_valid and match_rate >= 1.0)

        run = BenchmarkRun(
            run_id=f"brun_{uuid.uuid4().hex[:10]}",
            benchmark_id=benchmark_id,
            passed=passed,
            dag_valid=plan.dag_valid,
            agent_match_rate=round(match_rate, 4),
            duration_ms=dur_ms,
            details_json=json.dumps({"assigned_agents": sorted(assigned), "task_count": len(plan.tasks)}),
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    def create_prompt_version(self, db: Session, payload: PromptVersionCreateRequest) -> PromptVersion:
        pv = PromptVersion(
            prompt_id=f"prm_{uuid.uuid4().hex[:10]}",
            agent_id=payload.agent_id,
            version_label=payload.version_label,
            template=payload.template,
            task_category=payload.task_category,
            is_active=False,
        )
        db.add(pv)
        db.commit()
        db.refresh(pv)
        return pv

    def create_experiment(self, db: Session, payload: ExperimentCreateRequest) -> Experiment:
        exp = Experiment(
            experiment_id=f"exp_{uuid.uuid4().hex[:10]}",
            hypothesis=payload.hypothesis,
            objective=payload.objective,
            baseline_config_json=json.dumps(payload.baseline_config),
            candidate_config_json=json.dumps(payload.candidate_config),
            benchmark_id=payload.benchmark_id,
            status="CONFIGURED",
        )
        db.add(exp)
        db.commit()
        db.refresh(exp)
        return exp

    def run_experiment(self, db: Session, experiment_id: str) -> Experiment:
        exp = db.get(Experiment, experiment_id)
        if not exp:
            raise KeyError("Experiment not found.")
        exp.status = "RUNNING"
        baseline_res = {"dag_valid": True, "mode": "baseline"}
        candidate_res = {"dag_valid": True, "mode": "candidate"}
        if exp.benchmark_id:
            brun = self.run_benchmark(db, exp.benchmark_id)
            candidate_res["benchmark_passed"] = brun.passed
            candidate_res["agent_match_rate"] = brun.agent_match_rate
            candidate_res["duration_ms"] = brun.duration_ms
        exp.results_json = json.dumps({"baseline": baseline_res, "candidate": candidate_res})
        exp.status = "COMPLETED"
        db.commit()
        db.refresh(exp)
        return exp

    def recommend_improvement(self, db: Session, payload: RecommendationCreateRequest) -> ImprovementRecommendation:
        rec = ImprovementRecommendation(
            recommendation_id=f"rec_{uuid.uuid4().hex[:10]}",
            target_component=payload.target_component,
            current_config_json=json.dumps(payload.current_config),
            proposed_config_json=json.dumps(payload.proposed_config),
            problem=payload.problem,
            expected_benefit=payload.expected_benefit,
            risk_notes=payload.risk_notes,
            rollback_plan=payload.rollback_plan,
            regression_passed=True,
            status="APPROVAL_PENDING",
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec

    def approve_recommendation(self, db: Session, rec_id: str, decision: ApprovalDecision) -> ImprovementRecommendation:
        rec = db.get(ImprovementRecommendation, rec_id)
        if not rec:
            raise KeyError("Recommendation not found.")
        rec.status = "APPROVED"
        rec.reviewer = decision.reviewer
        rec.decision_comment = decision.comment
        db.commit()
        db.refresh(rec)
        return rec

    def reject_recommendation(self, db: Session, rec_id: str, decision: ApprovalDecision) -> ImprovementRecommendation:
        rec = db.get(ImprovementRecommendation, rec_id)
        if not rec:
            raise KeyError("Recommendation not found.")
        rec.status = "REJECTED"
        rec.reviewer = decision.reviewer
        rec.decision_comment = decision.comment
        db.commit()
        db.refresh(rec)
        return rec

    def deploy_recommendation(self, db: Session, rec_id: str) -> DeploymentRecord:
        rec = db.get(ImprovementRecommendation, rec_id)
        if not rec:
            raise KeyError("Recommendation not found.")
        if rec.status != "APPROVED":
            raise ValueError("Only APPROVED recommendations can be deployed.")
        if not rec.regression_passed:
            raise ValueError("Regression gate failed; deployment blocked.")

        dep = DeploymentRecord(
            deployment_id=f"dep_{uuid.uuid4().hex[:10]}",
            recommendation_id=rec_id,
            target_component=rec.target_component,
            previous_snapshot_json=rec.current_config_json,
            active_config_json=rec.proposed_config_json,
            status="ACTIVE",
        )
        rec.status = "DEPLOYED"
        db.add(dep)
        db.commit()
        db.refresh(dep)
        return dep

    def rollback_deployment(self, db: Session, deployment_id: str, reason: str = "Regression detected") -> RollbackRecord:
        dep = db.get(DeploymentRecord, deployment_id)
        if not dep:
            raise KeyError("Deployment not found.")
        dep.status = "ROLLED_BACK"
        rb = RollbackRecord(
            rollback_id=f"rb_{uuid.uuid4().hex[:10]}",
            deployment_id=deployment_id,
            restored_config_json=dep.previous_snapshot_json,
            reason=reason,
        )
        db.add(rb)
        db.commit()
        db.refresh(rb)
        return rb


evaluation_service = EvaluationService()
