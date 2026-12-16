from app.execution.schemas.execution import ExecutionStatus, TaskExecutionState


class InvalidStateTransitionError(ValueError):
    """Raised when an invalid execution or task state transition is attempted."""


ALLOWED_EXECUTION_TRANSITIONS: dict[ExecutionStatus, set[ExecutionStatus]] = {
    ExecutionStatus.CREATED: {ExecutionStatus.INITIALIZING, ExecutionStatus.CANCELLED, ExecutionStatus.FAILED},
    ExecutionStatus.INITIALIZING: {ExecutionStatus.READY, ExecutionStatus.FAILED, ExecutionStatus.CANCELLED},
    ExecutionStatus.READY: {ExecutionStatus.RUNNING, ExecutionStatus.CANCELLED, ExecutionStatus.FAILED},
    ExecutionStatus.RUNNING: {
        ExecutionStatus.PAUSED,
        ExecutionStatus.WAITING_FOR_APPROVAL,
        ExecutionStatus.COMPLETED,
        ExecutionStatus.PARTIALLY_COMPLETED,
        ExecutionStatus.FAILED,
        ExecutionStatus.CANCELLED,
    },
    ExecutionStatus.PAUSED: {ExecutionStatus.RUNNING, ExecutionStatus.CANCELLED},
    ExecutionStatus.WAITING_FOR_APPROVAL: {
        ExecutionStatus.RUNNING,
        ExecutionStatus.CANCELLED,
        ExecutionStatus.FAILED,
    },
    ExecutionStatus.COMPLETED: set(),
    ExecutionStatus.PARTIALLY_COMPLETED: {ExecutionStatus.RUNNING},
    ExecutionStatus.FAILED: {ExecutionStatus.RUNNING},
    ExecutionStatus.CANCELLED: set(),
}

ALLOWED_TASK_TRANSITIONS: dict[TaskExecutionState, set[TaskExecutionState]] = {
    TaskExecutionState.PENDING: {
        TaskExecutionState.DEPENDENCY_CHECK,
        TaskExecutionState.READY,
        TaskExecutionState.BLOCKED,
        TaskExecutionState.WAITING_FOR_APPROVAL,
        TaskExecutionState.CANCELLED,
        TaskExecutionState.SKIPPED,
    },
    TaskExecutionState.DEPENDENCY_CHECK: {
        TaskExecutionState.READY,
        TaskExecutionState.BLOCKED,
        TaskExecutionState.CANCELLED,
    },
    TaskExecutionState.READY: {
        TaskExecutionState.QUEUED,
        TaskExecutionState.RUNNING,
        TaskExecutionState.WAITING_FOR_APPROVAL,
        TaskExecutionState.PAUSED,
        TaskExecutionState.CANCELLED,
    },
    TaskExecutionState.QUEUED: {
        TaskExecutionState.RUNNING,
        TaskExecutionState.PAUSED,
        TaskExecutionState.CANCELLED,
    },
    TaskExecutionState.RUNNING: {
        TaskExecutionState.VALIDATING,
        TaskExecutionState.COMPLETED,
        TaskExecutionState.FAILED,
        TaskExecutionState.PAUSED,
        TaskExecutionState.CANCELLED,
        TaskExecutionState.WAITING_FOR_APPROVAL,
    },
    TaskExecutionState.VALIDATING: {
        TaskExecutionState.COMPLETED,
        TaskExecutionState.FAILED,
    },
    TaskExecutionState.FAILED: {
        TaskExecutionState.RETRY_PENDING,
        TaskExecutionState.READY,
        TaskExecutionState.CANCELLED,
    },
    TaskExecutionState.RETRY_PENDING: {
        TaskExecutionState.READY,
        TaskExecutionState.RUNNING,
        TaskExecutionState.FAILED,
        TaskExecutionState.CANCELLED,
    },
    TaskExecutionState.BLOCKED: {
        TaskExecutionState.READY,
        TaskExecutionState.CANCELLED,
        TaskExecutionState.SKIPPED,
    },
    TaskExecutionState.WAITING_FOR_APPROVAL: {
        TaskExecutionState.READY,
        TaskExecutionState.RUNNING,
        TaskExecutionState.CANCELLED,
        TaskExecutionState.FAILED,
    },
    TaskExecutionState.PAUSED: {
        TaskExecutionState.READY,
        TaskExecutionState.RUNNING,
        TaskExecutionState.CANCELLED,
    },
    TaskExecutionState.COMPLETED: set(),
    TaskExecutionState.CANCELLED: set(),
    TaskExecutionState.SKIPPED: set(),
}


def transition_execution_status(current: ExecutionStatus, target: ExecutionStatus) -> ExecutionStatus:
    if current == target:
        return current
    allowed = ALLOWED_EXECUTION_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise InvalidStateTransitionError(
            f"Invalid execution status transition: {current.value} -> {target.value}"
        )
    return target


def transition_task_state(current: TaskExecutionState, target: TaskExecutionState) -> TaskExecutionState:
    if current == target:
        return current
    allowed = ALLOWED_TASK_TRANSITIONS.get(current, set())
    if target not in allowed:
        raise InvalidStateTransitionError(
            f"Invalid task state transition: {current.value} -> {target.value}"
        )
    return target
