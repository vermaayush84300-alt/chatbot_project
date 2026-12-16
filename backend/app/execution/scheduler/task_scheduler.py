import json
from dataclasses import dataclass
from app.execution.engine.state_machine import transition_task_state
from app.execution.models.execution_models import ExecutionTask
from app.execution.schemas.execution import TaskExecutionState

PRIORITY_RANK = {"urgent": 0, "high": 1, "medium": 2, "low": 3}


@dataclass
class ScheduleDecision:
    ready_tasks: list[ExecutionTask]
    newly_blocked_tasks: list[tuple[ExecutionTask, str]]


class TaskScheduler:
    """Dependency-aware, priority-ordered scheduler with concurrency and duplicate-run locking."""

    def __init__(self) -> None:
        self._in_flight: set[str] = set()

    def try_acquire(self, task_execution_id: str) -> bool:
        if task_execution_id in self._in_flight:
            return False
        self._in_flight.add(task_execution_id)
        return True

    def release(self, task_execution_id: str) -> None:
        self._in_flight.discard(task_execution_id)

    def evaluate_tasks(self, tasks: list[ExecutionTask]) -> ScheduleDecision:
        by_plan_id = {t.plan_task_id: t for t in tasks}
        ready: list[ExecutionTask] = []
        newly_blocked: list[tuple[ExecutionTask, str]] = []

        for task in tasks:
            current_state = TaskExecutionState(task.state)
            if current_state in {
                TaskExecutionState.COMPLETED,
                TaskExecutionState.RUNNING,
                TaskExecutionState.VALIDATING,
                TaskExecutionState.CANCELLED,
                TaskExecutionState.SKIPPED,
                TaskExecutionState.WAITING_FOR_APPROVAL,
                TaskExecutionState.BLOCKED,
                TaskExecutionState.FAILED,
            }:
                continue

            if current_state == TaskExecutionState.RETRY_PENDING:
                ready.append(task)
                continue

            deps: list[str] = json.loads(task.depends_on_json or "[]")
            failed_deps = [
                dep_id
                for dep_id in deps
                if dep_id in by_plan_id
                and by_plan_id[dep_id].state in {
                    TaskExecutionState.FAILED.value,
                    TaskExecutionState.CANCELLED.value,
                    TaskExecutionState.BLOCKED.value,
                }
            ]
            if failed_deps:
                reason = f"Blocked because upstream task(s) {', '.join(failed_deps)} failed or were blocked."
                task.state = transition_task_state(current_state, TaskExecutionState.BLOCKED).value
                task.error_message = reason
                newly_blocked.append((task, reason))
                continue

            all_deps_done = all(
                dep_id in by_plan_id and by_plan_id[dep_id].state == TaskExecutionState.COMPLETED.value
                for dep_id in deps
            )
            if all_deps_done:
                if current_state == TaskExecutionState.PENDING:
                    task.state = transition_task_state(current_state, TaskExecutionState.READY).value
                ready.append(task)

        ready.sort(key=lambda t: (PRIORITY_RANK.get(t.priority, 2), t.position))
        return ScheduleDecision(ready_tasks=ready, newly_blocked_tasks=newly_blocked)


task_scheduler = TaskScheduler()
