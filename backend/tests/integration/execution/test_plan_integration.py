import pytest
from fastapi import HTTPException

from app.core.planning_engine import planning_engine
from app.database import crud
from app.execution.engine.plan_adapter import plan_adapter
from app.schemas.planning import PlanCreateRequest


def test_unapproved_plan_cannot_initialize_execution(test_db_session):
    db, _ = test_db_session
    parsed, plan = planning_engine.create_plan(
        PlanCreateRequest(
            instruction="Research the EV market in India and prepare a report.",
            use_llm=False,
        )
    )
    saved = crud.save_execution_plan(db, parsed, plan)

    with pytest.raises(HTTPException) as exc:
        plan_adapter.initialize_from_plan(db, saved.plan_id)
    assert exc.value.status_code == 409


def test_approved_plan_initializes_execution_and_blocks_duplicate(test_db_session):
    db, _ = test_db_session
    parsed, plan = planning_engine.create_plan(
        PlanCreateRequest(
            instruction="Research the online education market, compare 3 competitors, and prepare a report.",
            use_llm=False,
        )
    )
    saved = crud.save_execution_plan(db, parsed, plan)
    record = crud.get_plan_record(db, saved.plan_id)
    crud.add_approval_decision(db, record, "approved", "QA Reviewer", "Approved")

    session = plan_adapter.initialize_from_plan(db, saved.plan_id)
    assert session.source_plan_id == saved.plan_id
    assert session.status == "READY"
    assert session.total_tasks == len(saved.tasks)

    # Duplicate active execution is rejected
    with pytest.raises(HTTPException) as dup:
        plan_adapter.initialize_from_plan(db, saved.plan_id)
    assert dup.value.status_code == 409
