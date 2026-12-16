from dataclasses import dataclass
import networkx as nx


@dataclass
class DAGAnalysisResult:
    valid: bool
    execution_order: list[str]
    parallel_groups: list[list[str]]
    blocked_tasks: list[str]
    errors: list[str]


class DependencyManager:
    """Builds and validates task execution Directed Acyclic Graphs (DAGs) using NetworkX."""

    def analyze(self, tasks: list[dict]) -> DAGAnalysisResult:
        errors: list[str] = []
        graph = nx.DiGraph()

        task_ids = [t["task_id"] for t in tasks]
        seen: set[str] = set()
        duplicates: set[str] = set()
        for tid in task_ids:
            if tid in seen:
                duplicates.add(tid)
            seen.add(tid)

        if duplicates:
            errors.append(f"Duplicate task IDs detected: {', '.join(sorted(duplicates))}.")

        known_ids = set(task_ids)
        for tid in task_ids:
            graph.add_node(tid)

        for task in tasks:
            tid = task["task_id"]
            deps = task.get("depends_on", []) or []
            for dep in deps:
                if dep not in known_ids:
                    errors.append(f"Task '{tid}' depends on unknown task ID '{dep}'.")
                elif dep == tid:
                    errors.append(f"Task '{tid}' cannot depend on itself.")
                else:
                    graph.add_edge(dep, tid)

        if errors:
            return DAGAnalysisResult(
                valid=False,
                execution_order=[],
                parallel_groups=[],
                blocked_tasks=list(known_ids),
                errors=errors,
            )

        if not nx.is_directed_acyclic_graph(graph):
            cycles = list(nx.simple_cycles(graph))
            cycle_desc = " -> ".join(cycles[0] + [cycles[0][0]]) if cycles else "cycle detected"
            errors.append(f"Circular dependency detected in execution graph: {cycle_desc}.")
            return DAGAnalysisResult(
                valid=False,
                execution_order=[],
                parallel_groups=[],
                blocked_tasks=list(known_ids),
                errors=errors,
            )

        execution_order = list(nx.topological_sort(graph))
        parallel_groups = [sorted(list(gen)) for gen in nx.topological_generations(graph)]

        # Tasks that depend on upstream tasks or unassigned upstream tasks are blocked until predecessors finish
        unassigned_ids = {t["task_id"] for t in tasks if not t.get("assigned_agent")}
        blocked_tasks: list[str] = []
        for task in tasks:
            tid = task["task_id"]
            deps = task.get("depends_on", []) or []
            if deps:
                blocked_tasks.append(tid)
            elif tid in unassigned_ids:
                blocked_tasks.append(tid)

        return DAGAnalysisResult(
            valid=True,
            execution_order=execution_order,
            parallel_groups=parallel_groups,
            blocked_tasks=blocked_tasks,
            errors=[],
        )


dependency_manager = DependencyManager()
