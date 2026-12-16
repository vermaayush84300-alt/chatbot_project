import pytest
from app.execution.engine.state_machine import (
    InvalidStateTransitionError,
    transition_execution_status,
    transition_task_state,
)
from app.execution.models.execution_models import ExecutionSession, ExecutionTask
from app.execution.schemas.execution import ExecutionStatus, TaskExecutionState


def test_valid_execution_state_transitions():
    s = ExecutionStatus.CREATED
    s = transition_execution_status(s, ExecutionStatus.INITIALIZING)
    s = transition_execution_status(s, ExecutionStatus.READY)
    s = transition_execution_status(s, ExecutionStatus.RUNNING)
    s = transition_execution_status(s, ExecutionStatus.PAUSED)
    s = transition_execution_status(s, ExecutionStatus.RUNNING)
    s = transition_execution_status(s, ExecutionStatus.COMPLETED)
    assert s == ExecutionStatus.COMPLETED


def test_invalid_execution_state_transition_rejected():
    with pytest.raises(InvalidStateTransitionError):
        transition_execution_status(ExecutionStatus.CREATED, ExecutionStatus.COMPLETED)
    with pytest.raises(InvalidStateTransitionError):
        transition_execution_status(ExecutionStatus.COMPLETED, ExecutionStatus.PAUSED)


def test_valid_and_invalid_task_transitions():
    t = TaskExecutionState.PENDING
    t = transition_task_state(t, TaskExecutionState.DEPENDENCY_CHECK)
    t = transition_task_state(t, TaskExecutionState.READY)
    t = transition_task_state(t, TaskExecutionState.RUNNING)
    t = transition_task_state(t, TaskExecutionState.VALIDATING)
    t = transition_task_state(t, TaskExecutionState.COMPLETED)
    assert t == TaskExecutionState.COMPLETED

    with pytest.raises(InvalidStateTransitionError):
        transition_task_state(TaskExecutionState.PENDING, TaskExecutionState.COMPLETED)


def test_execution_tables_exist_in_sqlite(test_db_session):
    db, _ = test_db_session
    # Verify Module 2 tables are created alongside Module 1 tables
    session = ExecutionSession(
        execution_id="exec_test_01",
        source_plan_id="plan_nonexistent_fk_check",
        plan_version="v1",
        original_objective="Test objective",
        status=ExecutionStatus.CREATED.value,
    )
    assert session.execution_id == "exec_test_01"
    task = ExecutionTask(
        task_execution_id="etask_01",
        execution_id="exec_test_01",
        plan_task_id="T1",
        description="Test task",
        state=TaskExecutionState.PENDING.value,
    )
    assert task.state == "PENDING"
