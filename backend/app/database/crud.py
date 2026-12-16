import json
from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.agents.registry import AgentRegistry, default_registry
from app.models.planning import (
    AgentRecord,
    ApprovalRecord,
    ExecutionPlanRecord,
    PlanningRequestRecord,
    TaskDependencyRecord,
    TaskRecord,
)
from app.schemas.planning import (
    AgentAvailability,
    AgentCreateRequest,
    AgentDefinition,
    AgentUpdateRequest,
    ApprovalRecordOut,
    ExecutionPlanOut,
    ParsedInstruction,
    PlanSummaryOut,
    Priority,
    TaskNode,
)


def seed_default_agents(db: Session, registry: AgentRegistry | None = None) -> None:
    """Ensure the 8 default agents exist in SQLite without creating duplicates."""
    reg = registry or default_registry
    existing_ids = set(db.scalars(select(AgentRecord.agent_id)).all())
    added = False
    for agent in reg.list_agents():
        if agent.agent_id in existing_ids:
            continue
        db.add(
            AgentRecord(
                agent_id=agent.agent_id,
                agent_name=agent.agent_name,
                description=agent.description,
                capabilities_json=json.dumps(agent.capabilities),
                supported_task_types_json=json.dumps(agent.supported_task_types),
                required_input_json=json.dumps(agent.required_input),
                expected_output=agent.expected_output,
                availability=agent.availability.value,
                permissions_json=json.dumps(agent.permissions),
                is_default=True,
            )
        )
        added = True
    if added:
        db.commit()


def _agent_record_to_schema(record: AgentRecord, task_count: int = 0) -> AgentDefinition:
    return AgentDefinition(
        agent_id=record.agent_id,
        agent_name=record.agent_name,
        description=record.description,
        capabilities=json.loads(record.capabilities_json),
        supported_task_types=json.loads(record.supported_task_types_json),
        required_input=json.loads(record.required_input_json),
        expected_output=record.expected_output,
        availability=AgentAvailability(record.availability),
        permissions=json.loads(record.permissions_json),
        assigned_task_count=task_count,
    )


def get_agent_counts(db: Session) -> dict[str, int]:
    rows = db.execute(
        select(TaskRecord.assigned_agent, func.count(TaskRecord.id))
        .where(TaskRecord.assigned_agent.is_not(None))
        .group_by(TaskRecord.assigned_agent)
    ).all()
    return {agent_id: int(count) for agent_id, count in rows if agent_id}


def list_agents_from_db(db: Session) -> list[AgentDefinition]:
    seed_default_agents(db)
    counts = get_agent_counts(db)
    records = db.scalars(select(AgentRecord).order_by(AgentRecord.created_at, AgentRecord.agent_id)).all()
    return [_agent_record_to_schema(r, counts.get(r.agent_id, 0)) for r in records]


def build_registry_from_db(db: Session) -> AgentRegistry:
    reg = AgentRegistry(config_dir=default_registry._config_dir)
    for agent in list_agents_from_db(db):
        reg.upsert_agent(agent)
    return reg


def register_agent_in_db(db: Session, payload: AgentCreateRequest) -> AgentDefinition:
    seed_default_agents(db)
    reg = build_registry_from_db(db)
    created = reg.register_agent(payload)
    existing_name = db.scalar(select(AgentRecord).where(AgentRecord.agent_name.ilike(created.agent_name)))
    if existing_name:
        raise ValueError(f"Agent '{created.agent_name}' already exists.")
    record = AgentRecord(
        agent_id=created.agent_id,
        agent_name=created.agent_name,
        description=created.description,
        capabilities_json=json.dumps(created.capabilities),
        supported_task_types_json=json.dumps(created.supported_task_types),
        required_input_json=json.dumps(created.required_input),
        expected_output=created.expected_output,
        availability=created.availability.value,
        permissions_json=json.dumps(created.permissions),
        is_default=False,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _agent_record_to_schema(record, 0)


def update_agent_in_db(db: Session, agent_id: str, payload: AgentUpdateRequest) -> AgentDefinition:
    seed_default_agents(db)
    record = db.get(AgentRecord, agent_id)
    if not record:
        raise KeyError(f"Agent '{agent_id}' not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "agent_name" in updates and updates["agent_name"] is not None:
        record.agent_name = updates["agent_name"].strip()
    if "description" in updates and updates["description"] is not None:
        record.description = updates["description"].strip()
    if "capabilities" in updates and updates["capabilities"] is not None:
        record.capabilities_json = json.dumps(updates["capabilities"])
    if "supported_task_types" in updates and updates["supported_task_types"] is not None:
        record.supported_task_types_json = json.dumps(updates["supported_task_types"])
    if "required_input" in updates and updates["required_input"] is not None:
        record.required_input_json = json.dumps(updates["required_input"])
    if "expected_output" in updates and updates["expected_output"] is not None:
        record.expected_output = updates["expected_output"]
    if "availability" in updates and updates["availability"] is not None:
        val = updates["availability"]
        record.availability = val.value if hasattr(val, "value") else str(val)
    if "permissions" in updates and updates["permissions"] is not None:
        record.permissions_json = json.dumps(updates["permissions"])
    db.commit()
    db.refresh(record)
    counts = get_agent_counts(db)
    return _agent_record_to_schema(record, counts.get(record.agent_id, 0))


def save_execution_plan(
    db: Session,
    parsed: ParsedInstruction,
    plan_out: ExecutionPlanOut,
) -> ExecutionPlanOut:
    req_record = db.get(PlanningRequestRecord, plan_out.request_id)
    if not req_record:
        req_record = PlanningRequestRecord(
            request_id=plan_out.request_id,
            original_instruction=parsed.original_instruction,
            domain=parsed.domain,
            constraints_json=json.dumps(parsed.constraints),
            requirements_json=json.dumps(parsed.requirements),
            deliverables_json=json.dumps(parsed.requested_deliverables),
            missing_information_json=json.dumps(parsed.missing_information),
            priority=parsed.priority.value,
            deadline=parsed.deadline,
            parsed_json=parsed.model_dump_json(),
        )
        db.add(req_record)

    plan_record = ExecutionPlanRecord(
        plan_id=plan_out.plan_id,
        request_id=plan_out.request_id,
        goal=plan_out.goal,
        domain=plan_out.domain,
        summary=plan_out.summary,
        status=plan_out.status,
        priority=plan_out.priority.value,
        deadline=plan_out.deadline,
        constraints_json=json.dumps(plan_out.constraints),
        requirements_json=json.dumps(plan_out.requirements),
        deliverables_json=json.dumps(plan_out.deliverables),
        missing_information_json=json.dumps(plan_out.missing_information),
        execution_order_json=json.dumps(plan_out.execution_order),
        parallel_groups_json=json.dumps(plan_out.parallel_groups),
        blocked_tasks_json=json.dumps(plan_out.blocked_tasks),
        dag_valid=plan_out.dag_valid,
        validation_errors_json=json.dumps(plan_out.validation_errors),
        approval_required=plan_out.approval_required,
        planner_mode=plan_out.planner_mode,
        llm_provider=plan_out.llm_provider,
    )
    db.add(plan_record)

    _replace_plan_tasks_and_deps(db, plan_record, plan_out.tasks)
    db.commit()
    return get_plan_by_id(db, plan_out.plan_id)  # type: ignore[return-value]


def _replace_plan_tasks_and_deps(
    db: Session,
    plan_record: ExecutionPlanRecord,
    tasks: list[TaskNode],
) -> None:
    plan_record.tasks.clear()
    plan_record.dependencies.clear()
    db.flush()

    for idx, task in enumerate(tasks):
        plan_record.tasks.append(
            TaskRecord(
                plan_id=plan_record.plan_id,
                task_id=task.task_id,
                position=idx,
                description=task.description,
                objective=task.objective,
                task_type=task.task_type,
                assigned_agent=task.assigned_agent,
                assigned_agent_name=task.assigned_agent_name,
                assignment_explanation=task.assignment_explanation,
                missing_capabilities_json=json.dumps(task.missing_capabilities),
                human_intervention_required=task.human_intervention_required,
                required_capabilities_json=json.dumps(task.required_capabilities),
                required_inputs_json=json.dumps(task.required_inputs),
                expected_output=task.expected_output,
                depends_on_json=json.dumps(task.depends_on),
                priority=task.priority.value,
                complexity=task.complexity,
                validation_criteria_json=json.dumps(task.validation_criteria),
                status=task.status,
            )
        )
        for dep_id in task.depends_on:
            plan_record.dependencies.append(
                TaskDependencyRecord(
                    plan_id=plan_record.plan_id,
                    upstream_task_id=dep_id,
                    downstream_task_id=task.task_id,
                )
            )


def _plan_record_to_schema(record: ExecutionPlanRecord) -> ExecutionPlanOut:
    tasks = [
        TaskNode(
            task_id=t.task_id,
            description=t.description,
            objective=t.objective,
            task_type=t.task_type,
            assigned_agent=t.assigned_agent,
            assigned_agent_name=t.assigned_agent_name,
            assignment_explanation=t.assignment_explanation,
            missing_capabilities=json.loads(t.missing_capabilities_json),
            human_intervention_required=t.human_intervention_required,
            required_capabilities=json.loads(t.required_capabilities_json),
            required_inputs=json.loads(t.required_inputs_json),
            expected_output=t.expected_output,
            depends_on=json.loads(t.depends_on_json),
            priority=Priority(t.priority),
            complexity=t.complexity if t.complexity in {"low", "medium", "high"} else "medium",
            validation_criteria=json.loads(t.validation_criteria_json),
            status=t.status if t.status in {"pending", "blocked", "ready", "unassigned"} else "pending",
        )
        for t in sorted(record.tasks, key=lambda x: x.position)
    ]
    approvals = [
        ApprovalRecordOut(
            id=a.id,
            plan_id=a.plan_id,
            decision=a.decision,
            reviewer=a.reviewer,
            comment=a.comment,
            decided_at=a.decided_at,
        )
        for a in record.approval_records
    ]
    return ExecutionPlanOut(
        plan_id=record.plan_id,
        request_id=record.request_id,
        original_instruction=record.request.original_instruction if record.request else record.goal,
        goal=record.goal,
        domain=record.domain,
        summary=record.summary,
        status=record.status,
        priority=Priority(record.priority),
        deadline=record.deadline,
        constraints=json.loads(record.constraints_json),
        requirements=json.loads(record.requirements_json),
        deliverables=json.loads(record.deliverables_json),
        missing_information=json.loads(record.missing_information_json),
        tasks=tasks,
        execution_order=json.loads(record.execution_order_json),
        parallel_groups=json.loads(record.parallel_groups_json),
        blocked_tasks=json.loads(record.blocked_tasks_json),
        dag_valid=record.dag_valid,
        validation_errors=json.loads(record.validation_errors_json),
        approval_required=record.approval_required,
        planner_mode=record.planner_mode,
        llm_provider=record.llm_provider,
        created_at=record.created_at,
        updated_at=record.updated_at,
        approval_records=approvals,
    )


def get_plan_record(db: Session, plan_id: str) -> ExecutionPlanRecord | None:
    stmt = (
        select(ExecutionPlanRecord)
        .options(
            selectinload(ExecutionPlanRecord.request),
            selectinload(ExecutionPlanRecord.tasks),
            selectinload(ExecutionPlanRecord.dependencies),
            selectinload(ExecutionPlanRecord.approval_records),
        )
        .where(ExecutionPlanRecord.plan_id == plan_id)
    )
    return db.scalar(stmt)


def get_plan_by_id(db: Session, plan_id: str) -> ExecutionPlanOut | None:
    record = get_plan_record(db, plan_id)
    if not record:
        return None
    return _plan_record_to_schema(record)


def list_plans(db: Session, limit: int = 50) -> list[PlanSummaryOut]:
    stmt = (
        select(ExecutionPlanRecord)
        .options(selectinload(ExecutionPlanRecord.tasks))
        .order_by(ExecutionPlanRecord.created_at.desc())
        .limit(limit)
    )
    records = db.scalars(stmt).all()
    return [
        PlanSummaryOut(
            plan_id=r.plan_id,
            goal=r.goal,
            domain=r.domain,
            status=r.status,
            priority=Priority(r.priority),
            task_count=len(r.tasks),
            dag_valid=r.dag_valid,
            planner_mode=r.planner_mode,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in records
    ]


def update_plan_in_db(
    db: Session,
    record: ExecutionPlanRecord,
    updated: ExecutionPlanOut,
) -> ExecutionPlanOut:
    record.goal = updated.goal
    record.domain = updated.domain
    record.summary = updated.summary
    record.status = updated.status
    record.priority = updated.priority.value
    record.deadline = updated.deadline
    record.constraints_json = json.dumps(updated.constraints)
    record.requirements_json = json.dumps(updated.requirements)
    record.deliverables_json = json.dumps(updated.deliverables)
    record.missing_information_json = json.dumps(updated.missing_information)
    record.execution_order_json = json.dumps(updated.execution_order)
    record.parallel_groups_json = json.dumps(updated.parallel_groups)
    record.blocked_tasks_json = json.dumps(updated.blocked_tasks)
    record.dag_valid = updated.dag_valid
    record.validation_errors_json = json.dumps(updated.validation_errors)
    record.planner_mode = updated.planner_mode
    record.llm_provider = updated.llm_provider
    record.updated_at = datetime.now(timezone.utc)

    _replace_plan_tasks_and_deps(db, record, updated.tasks)
    db.commit()
    return get_plan_by_id(db, record.plan_id)  # type: ignore[return-value]


def add_approval_decision(
    db: Session,
    record: ExecutionPlanRecord,
    decision: str,
    reviewer: str,
    comment: str | None = None,
) -> ExecutionPlanOut:
    record.status = decision
    record.updated_at = datetime.now(timezone.utc)
    record.approval_records.append(
        ApprovalRecord(
            plan_id=record.plan_id,
            decision=decision,
            reviewer=reviewer,
            comment=comment,
        )
    )
    db.commit()
    return get_plan_by_id(db, record.plan_id)  # type: ignore[return-value]
