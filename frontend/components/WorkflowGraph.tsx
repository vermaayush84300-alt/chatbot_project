"use client";

import "reactflow/dist/style.css";
import { useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  MarkerType,
  MiniMap,
  Position,
  type Edge,
  type Node,
} from "reactflow";
import type { ExecutionPlan, PlanSummary } from "@/types/planning";

interface WorkflowGraphProps {
  plan: ExecutionPlan | null;
  plans?: PlanSummary[];
  onSelectPlan?: (planId: string) => void;
}

export function buildDagLayout(plan: ExecutionPlan): { nodes: Node[]; edges: Edge[] } {
  const layerMap = new Map<string, number>();
  plan.parallel_groups.forEach((group, layerIndex) => {
    group.forEach((tid) => layerMap.set(tid, layerIndex));
  });

  const rowsPerLayer = new Map<number, number>();
  const nodes: Node[] = plan.tasks.map((task, idx) => {
    const layer = layerMap.get(task.task_id) ?? idx;
    const row = rowsPerLayer.get(layer) ?? 0;
    rowsPerLayer.set(layer, row + 1);

    const isUnassigned = !task.assigned_agent;
    const isBlocked = task.status === "blocked";

    return {
      id: task.task_id,
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      position: { x: layer * 360 + 40, y: row * 195 + 40 },
      data: {
        label: (
          <div className="w-72 text-left">
            <div className="flex items-center justify-between gap-2">
              <span className="rounded bg-slate-900 px-2.5 py-0.5 font-mono text-xs font-bold text-white">
                {task.task_id}
              </span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase ${
                  isUnassigned
                    ? "bg-rose-100 text-rose-800"
                    : isBlocked
                      ? "bg-amber-100 text-amber-800"
                      : "bg-emerald-100 text-emerald-800"
                }`}
              >
                {task.status}
              </span>
            </div>
            <div className="mt-2.5 line-clamp-3 text-sm font-semibold leading-snug text-slate-900">{task.description}</div>
            <div className="mt-2.5 flex items-center justify-between border-t border-slate-100 pt-2 text-xs text-slate-600">
              <span className="font-semibold text-indigo-700">
                {task.assigned_agent_name || "Unassigned"}
              </span>
              <span className="uppercase text-slate-500">{task.priority}</span>
            </div>
          </div>
        ),
      },
      style: {
        background: "#ffffff",
        border: isUnassigned
          ? "2px solid #e11d48"
          : isBlocked
            ? "1.5px solid #f59e0b"
            : "1.5px solid #4f46e5",
        borderRadius: "14px",
        padding: "14px",
        boxShadow: "0 4px 12px rgba(15, 23, 42, 0.08)",
        width: 315,
      },
    };
  });

  const edges: Edge[] = [];
  plan.tasks.forEach((task) => {
    task.depends_on.forEach((depId) => {
      edges.push({
        id: `${depId}->${task.task_id}`,
        source: depId,
        target: task.task_id,
        animated: true,
        style: { stroke: "#4f46e5", strokeWidth: 2 },
        markerEnd: { type: MarkerType.ArrowClosed, color: "#4f46e5" },
      });
    });
  });

  return { nodes, edges };
}

export function WorkflowGraph({ plan, plans = [], onSelectPlan }: WorkflowGraphProps) {
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const { nodes, edges } = useMemo(() => {
    if (!plan) return { nodes: [], edges: [] };
    return buildDagLayout(plan);
  }, [plan]);

  const selectedTask = plan?.tasks.find((task) => task.task_id === selectedTaskId) ?? plan?.tasks[0] ?? null;

  if (!plan) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
        No active plan selected. Generate or select a plan to inspect its interactive DAG workflow.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Interactive Workflow DAG</h1>
          <p className="text-xs text-slate-600">
            {plan.goal} · {plan.tasks.length} tasks · Columns show execution stages. Select a task to inspect its own details.
          </p>
        </div>
        {plans.length > 0 && onSelectPlan && (
          <select
            value={plan.plan_id}
            onChange={(e) => onSelectPlan(e.target.value)}
            className="max-w-xs rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800"
          >
            {plans.map((p) => (
              <option key={p.plan_id} value={p.plan_id}>
                {p.plan_id} ({p.task_count} tasks) — {p.goal.slice(0, 40)}
              </option>
            ))}
          </select>
        )}
        <div className="flex flex-wrap items-center gap-3 text-xs font-medium">
          <span className="inline-flex items-center gap-1.5 text-slate-700">
            <span className="h-3 w-3 rounded-full border-2 border-indigo-600 bg-white" /> Ready / Root
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-700">
            <span className="h-3 w-3 rounded-full border-2 border-amber-500 bg-white" /> Blocked on Upstream
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-700">
            <span className="h-3 w-3 rounded-full border-2 border-rose-600 bg-white" /> Unassigned (Needs Human)
          </span>
        </div>
      </div>

      {!plan.dag_valid && plan.validation_errors.length > 0 && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
          <div className="font-semibold">DAG Validation Errors:</div>
          <ul className="mt-1 list-disc pl-4">
            {plan.validation_errors.map((err, i) => (
              <li key={i}>{err}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="workflow-canvas h-[620px] w-full overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <ReactFlow
          key={plan.plan_id}
          nodes={nodes}
          edges={edges}
          fitView
          minZoom={0.35}
          maxZoom={1.5}
          fitViewOptions={{ padding: 0.15 }}
          onNodeClick={(_, node) => setSelectedTaskId(node.id)}
        >
          <Background color="#cbd5e1" gap={18} />
          <Controls />
          <MiniMap pannable zoomable />
        </ReactFlow>
      </div>

      {selectedTask && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm" aria-live="polite">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wide text-indigo-600">Selected task · {selectedTask.task_id}</p>
              <h2 className="mt-1 text-base font-bold text-slate-900">{selectedTask.description}</h2>
            </div>
            <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold uppercase text-slate-600">{selectedTask.status}</span>
          </div>
          <p className="mt-3 text-sm text-slate-700">{selectedTask.objective}</p>
          <div className="mt-4 grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg bg-slate-50 p-3"><div className="font-semibold text-slate-500">Assigned agent</div><div className="mt-1 text-slate-800">{selectedTask.assigned_agent_name || "Needs assignment"}</div></div>
            <div className="rounded-lg bg-slate-50 p-3"><div className="font-semibold text-slate-500">Expected output</div><div className="mt-1 text-slate-800">{selectedTask.expected_output || "Not specified"}</div></div>
            <div className="rounded-lg bg-slate-50 p-3"><div className="font-semibold text-slate-500">Dependencies</div><div className="mt-1 text-slate-800">{selectedTask.depends_on.length ? selectedTask.depends_on.join(", ") : "None · root task"}</div></div>
            <div className="rounded-lg bg-slate-50 p-3"><div className="font-semibold text-slate-500">Validation criteria</div><div className="mt-1 text-slate-800">{selectedTask.validation_criteria.length ? selectedTask.validation_criteria.join(" · ") : "Not specified"}</div></div>
          </div>
        </section>
      )}
    </div>
  );
}
