"use client";

import { AlertTriangle, CheckCircle2, Plus, RefreshCw, Save, Trash2, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import type { AgentDefinition, ExecutionPlan, Priority, TaskNode } from "@/types/planning";

interface ApprovalWorkspaceProps {
  plan: ExecutionPlan | null;
  agents: AgentDefinition[];
  loading: boolean;
  onSaveEdits: (
    planId: string,
    payload: { goal?: string; priority?: Priority; constraints?: string[]; tasks?: TaskNode[] },
  ) => Promise<ExecutionPlan | null>;
  onRegenerate: (planId: string) => Promise<ExecutionPlan | null>;
  onApprove: (planId: string, reviewer: string, comment: string) => Promise<ExecutionPlan | null>;
  onReject: (planId: string, reviewer: string, reason: string) => Promise<ExecutionPlan | null>;
}

export function ApprovalWorkspace({
  plan,
  agents,
  loading,
  onSaveEdits,
  onRegenerate,
  onApprove,
  onReject,
}: ApprovalWorkspaceProps) {
  const [goalDraft, setGoalDraft] = useState("");
  const [priorityDraft, setPriorityDraft] = useState<Priority>("medium");
  const [tasksDraft, setTasksDraft] = useState<TaskNode[]>([]);
  const [reviewer, setReviewer] = useState("Human Reviewer");
  const [decisionNote, setDecisionNote] = useState("");
  const [newTaskDesc, setNewTaskDesc] = useState("");
  const [newTaskAgent, setNewTaskAgent] = useState("");

  useEffect(() => {
    if (plan) {
      setGoalDraft(plan.goal);
      setPriorityDraft(plan.priority);
      setTasksDraft(plan.tasks.map((t) => ({ ...t, depends_on: [...t.depends_on] })));
    }
  }, [plan]);

  if (!plan) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
        Select or generate a plan first to edit tasks, review dependencies, and approve or reject.
      </div>
    );
  }

  const isLocked = plan.status === "approved" || plan.status === "rejected";

  function updateTask(index: number, patch: Partial<TaskNode>) {
    setTasksDraft((prev) => prev.map((t, i) => (i === index ? { ...t, ...patch } : t)));
  }

  function toggleDependency(taskIndex: number, depId: string) {
    setTasksDraft((prev) =>
      prev.map((t, i) => {
        if (i !== taskIndex) return t;
        const exists = t.depends_on.includes(depId);
        return {
          ...t,
          depends_on: exists ? t.depends_on.filter((d) => d !== depId) : [...t.depends_on, depId],
        };
      }),
    );
  }

  function addTask() {
    if (!newTaskDesc.trim()) return;
    const existingNums = tasksDraft
      .map((t) => Number(t.task_id.replace(/\D/g, "")))
      .filter((n) => !Number.isNaN(n));
    const nextNum = existingNums.length > 0 ? Math.max(...existingNums) + 1 : tasksDraft.length + 1;
    const chosen = agents.find((a) => a.agent_id === newTaskAgent);
    const added: TaskNode = {
      task_id: `T${nextNum}`,
      description: newTaskDesc.trim(),
      objective: newTaskDesc.trim(),
      task_type: chosen?.supported_task_types[0] || "general",
      assigned_agent: chosen ? chosen.agent_id : null,
      assigned_agent_name: chosen ? chosen.agent_name : null,
      assignment_explanation: "Manually added during human review.",
      missing_capabilities: [],
      human_intervention_required: !chosen,
      required_capabilities: chosen ? chosen.capabilities.slice(0, 2) : ["planning"],
      required_inputs: ["Reviewer context"],
      expected_output: "Custom task deliverable",
      depends_on: [],
      priority: priorityDraft,
      complexity: "medium",
      validation_criteria: ["Reviewed by human operator"],
      status: "pending",
    };
    setTasksDraft((prev) => [...prev, added]);
    setNewTaskDesc("");
    setNewTaskAgent("");
  }

  function deleteTask(taskId: string) {
    setTasksDraft((prev) =>
      prev
        .filter((t) => t.task_id !== taskId)
        .map((t) => ({ ...t, depends_on: t.depends_on.filter((d) => d !== taskId) })),
    );
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-slate-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-slate-700">
                {plan.plan_id}
              </span>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  plan.status === "approved"
                    ? "bg-emerald-50 text-emerald-700"
                    : plan.status === "rejected"
                      ? "bg-rose-50 text-rose-700"
                      : plan.status === "invalid"
                        ? "bg-rose-100 text-rose-800"
                        : "bg-amber-50 text-amber-700"
                }`}
              >
                {plan.status}
              </span>
            </div>
            <h1 className="mt-2 text-xl font-bold text-slate-900">Human Review & Approval Workspace</h1>
            <p className="text-xs text-slate-600">
              Approving marks this plan ready for Module 2+ execution. Module 1 does not execute specialist agents.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={loading || isLocked}
              onClick={() =>
                onSaveEdits(plan.plan_id, {
                  goal: goalDraft,
                  priority: priorityDraft,
                  tasks: tasksDraft,
                })
              }
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-45"
            >
              <Save className="h-3.5 w-3.5" /> Save & Re-validate
            </button>
            <button
              type="button"
              disabled={loading || isLocked}
              onClick={() => onRegenerate(plan.plan_id)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-45"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Regenerate
            </button>
          </div>
        </div>

        {!plan.dag_valid && plan.validation_errors.length > 0 && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <div>
              <div className="font-semibold">Validation Error (Approval blocked until resolved):</div>
              <ul className="mt-1 list-disc pl-4">
                {plan.validation_errors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            </div>
          </div>
        )}

        <div className="mt-5 grid gap-4 md:grid-cols-4">
          <div className="md:col-span-3">
            <label className="mb-1 block text-xs font-semibold text-slate-600">Plan Goal</label>
            <input
              type="text"
              disabled={isLocked}
              value={goalDraft}
              onChange={(e) => setGoalDraft(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 disabled:bg-slate-50"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Plan Priority</label>
            <select
              disabled={isLocked}
              value={priorityDraft}
              onChange={(e) => setPriorityDraft(e.target.value as Priority)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 disabled:bg-slate-50"
            >
              <option value="low">low</option>
              <option value="medium">medium</option>
              <option value="high">high</option>
              <option value="urgent">urgent</option>
            </select>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        {tasksDraft.map((task, idx) => (
          <div key={task.task_id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="rounded-md bg-slate-900 px-2.5 py-1 font-mono text-xs font-bold text-white">
                  {task.task_id}
                </span>
                <span className="text-xs text-slate-500">Type: {task.task_type}</span>
              </div>
              {!isLocked && (
                <button
                  type="button"
                  onClick={() => deleteTask(task.task_id)}
                  className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete Task
                </button>
              )}
            </div>

            <div className="mt-3 grid gap-3 md:grid-cols-4">
              <div className="md:col-span-2">
                <label className="mb-1 block text-xs font-semibold text-slate-600">Task Description</label>
                <input
                  type="text"
                  disabled={isLocked}
                  value={task.description}
                  onChange={(e) => updateTask(idx, { description: e.target.value })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 disabled:bg-slate-50"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Assigned Agent</label>
                <select
                  disabled={isLocked}
                  value={task.assigned_agent || ""}
                  onChange={(e) => {
                    const id = e.target.value || null;
                    const found = agents.find((a) => a.agent_id === id);
                    updateTask(idx, {
                      assigned_agent: id,
                      assigned_agent_name: found ? found.agent_name : null,
                    });
                  }}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 disabled:bg-slate-50"
                >
                  <option value="">Unassigned</option>
                  {agents.map((a) => (
                    <option key={a.agent_id} value={a.agent_id}>
                      {a.agent_name} ({a.availability})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-600">Priority</label>
                <select
                  disabled={isLocked}
                  value={task.priority}
                  onChange={(e) => updateTask(idx, { priority: e.target.value as Priority })}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 disabled:bg-slate-50"
                >
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                  <option value="urgent">urgent</option>
                </select>
              </div>
            </div>

            <div className="mt-3">
              <div className="mb-1 text-xs font-semibold text-slate-600">Dependencies (Prerequisites)</div>
              <div className="flex flex-wrap gap-2">
                {tasksDraft
                  .filter((other) => other.task_id !== task.task_id)
                  .map((other) => {
                    const checked = task.depends_on.includes(other.task_id);
                    return (
                      <button
                        key={other.task_id}
                        type="button"
                        disabled={isLocked}
                        onClick={() => toggleDependency(idx, other.task_id)}
                        className={`rounded-lg border px-2.5 py-1 font-mono text-xs transition ${
                          checked
                            ? "border-indigo-500 bg-indigo-50 font-semibold text-indigo-700"
                            : "border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100"
                        } disabled:opacity-50`}
                      >
                        {checked ? "✓ " : "+ "}
                        {other.task_id}
                      </button>
                    );
                  })}
              </div>
            </div>
          </div>
        ))}

        {!isLocked && (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-5">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-600">
              Add New Task to Plan
            </div>
            <div className="grid gap-3 md:grid-cols-4">
              <input
                type="text"
                value={newTaskDesc}
                onChange={(e) => setNewTaskDesc(e.target.value)}
                placeholder="Describe the new task..."
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2"
              />
              <select
                value={newTaskAgent}
                onChange={(e) => setNewTaskAgent(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Auto-select / Unassigned</option>
                {agents.map((a) => (
                  <option key={a.agent_id} value={a.agent_id}>
                    {a.agent_name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={!newTaskDesc.trim()}
                onClick={addTask}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-45"
              >
                <Plus className="h-3.5 w-3.5" /> Add Task
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900">Approval Decision</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-600">Reviewer</label>
            <input
              type="text"
              value={reviewer}
              onChange={(e) => setReviewer(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-semibold text-slate-600">
              Approval Comment or Rejection Reason
            </label>
            <input
              type="text"
              value={decisionNote}
              onChange={(e) => setDecisionNote(e.target.value)}
              placeholder="Required if rejecting; optional comment for approval"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-3">
          <button
            type="button"
            disabled={loading || isLocked || !plan.dag_valid}
            onClick={() => onApprove(plan.plan_id, reviewer, decisionNote)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-45"
          >
            <CheckCircle2 className="h-4 w-4" /> Approve Plan
          </button>
          <button
            type="button"
            disabled={loading || isLocked || decisionNote.trim().length < 3}
            onClick={() => onReject(plan.plan_id, reviewer, decisionNote)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-rose-700 disabled:opacity-45"
          >
            <XCircle className="h-4 w-4" /> Reject Plan
          </button>
        </div>

        {plan.approval_records.length > 0 && (
          <div className="mt-6 border-t border-slate-100 pt-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Approval Audit Log</h3>
            <div className="mt-2 space-y-2">
              {plan.approval_records.map((rec) => (
                <div key={rec.id} className="rounded-lg bg-slate-50 px-3.5 py-2.5 text-xs text-slate-700">
                  <span className="font-semibold uppercase">{rec.decision}</span> by{" "}
                  <span className="font-semibold">{rec.reviewer}</span> at{" "}
                  {new Date(rec.decided_at).toLocaleString()}
                  {rec.comment ? ` — "${rec.comment}"` : ""}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
