"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, Download, Pause, Play, RefreshCw, Rocket, XCircle } from "lucide-react";
import { executionService } from "@/services/executionService";
import type {
  AgentMessageRecord,
  ExecutionEventRecord,
  ExecutionReport,
  ExecutionSession,
  ExecutionTask,
  TaskArtifactRecord,
  ToolCallRecord,
} from "@/types/execution";
import type { PlanSummary } from "@/types/planning";

interface ExecutionViewProps {
  plans: PlanSummary[];
  onGoToApprovals?: () => void;
}

export function ExecutionView({ plans, onGoToApprovals }: ExecutionViewProps) {
  const approvedPlans = plans.filter((p) => p.status === "approved");
  const [selectedPlanId, setSelectedPlanId] = useState(approvedPlans[0]?.plan_id || "");
  const [executions, setExecutions] = useState<ExecutionSession[]>([]);
  const [activeExecId, setActiveExecId] = useState<string | null>(null);
  const [session, setSession] = useState<ExecutionSession | null>(null);
  const [tasks, setTasks] = useState<ExecutionTask[]>([]);
  const [toolCalls, setToolCalls] = useState<ToolCallRecord[]>([]);
  const [messages, setMessages] = useState<AgentMessageRecord[]>([]);
  const [events, setEvents] = useState<ExecutionEventRecord[]>([]);
  const [artifacts, setArtifacts] = useState<TaskArtifactRecord[]>([]);
  const [report, setReport] = useState<ExecutionReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedPlanId && approvedPlans.length > 0) {
      setSelectedPlanId(approvedPlans[0].plan_id);
    }
  }, [approvedPlans, selectedPlanId]);

  const loadList = useCallback(async () => {
    try {
      const list = await executionService.listExecutions();
      setExecutions(list);
      if (!activeExecId && list.length > 0) {
        setActiveExecId(list[0].execution_id);
      }
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load executions.");
    }
  }, [activeExecId]);

  const loadDetail = useCallback(async (execId: string) => {
    try {
      const [s, t, tc, m, ev, art] = await Promise.all([
        executionService.getExecution(execId),
        executionService.getTasks(execId),
        executionService.getToolCalls(execId),
        executionService.getMessages(execId),
        executionService.getEvents(execId),
        executionService.getArtifacts(execId),
      ]);
      setSession(s);
      setTasks(t);
      setToolCalls(tc);
      setMessages(m);
      setEvents(ev);
      setArtifacts(art);
      if (["COMPLETED", "PARTIALLY_COMPLETED", "FAILED"].includes(s.status)) {
        setReport(await executionService.getReport(execId));
      } else {
        setReport(null);
      }
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load execution details.");
    }
  }, []);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    if (!activeExecId) return;
    loadDetail(activeExecId);
    const timer = setInterval(() => loadDetail(activeExecId), 2000);
    return () => clearInterval(timer);
  }, [activeExecId, loadDetail]);

  async function handleLaunch() {
    if (!selectedPlanId) return;
    setBusy(true);
    setError(null);
    try {
      const created = await executionService.createFromPlan(selectedPlanId);
      await executionService.start(created.execution_id);
      setActiveExecId(created.execution_id);
      await loadList();
      await loadDetail(created.execution_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to launch execution.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold text-slate-900">Module 2 · Autonomous Execution Engine</h1>
            <p className="text-sm text-slate-600">
              Launch approved Module 1 plans, monitor specialist agents in real time, and inspect artifacts & reports.
            </p>
          </div>
          <button
            type="button"
            onClick={loadList}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
            {error}
          </div>
        )}

        <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-600">
            <Rocket className="h-3.5 w-3.5 text-indigo-600" /> Launch from Approved Plan
          </div>
          {approvedPlans.length === 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-slate-600">
                You have {plans.length} plan(s) awaiting approval. Approve a plan before running Module 2 execution.
              </p>
              {onGoToApprovals && (
                <button
                  type="button"
                  onClick={onGoToApprovals}
                  className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  Go to Approvals →
                </button>
              )}
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-3">
              <select
                value={selectedPlanId}
                onChange={(e) => setSelectedPlanId(e.target.value)}
                className="min-w-[260px] flex-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {approvedPlans.map((p) => (
                  <option key={p.plan_id} value={p.plan_id}>
                    {p.plan_id} — {p.goal} ({p.task_count} tasks)
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={busy || !selectedPlanId}
                onClick={handleLaunch}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Play className="h-4 w-4" /> Initialize & Start
              </button>
            </div>
          )}
        </div>

        {executions.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {executions.slice(0, 6).map((ex) => (
              <button
                key={ex.execution_id}
                type="button"
                onClick={() => setActiveExecId(ex.execution_id)}
                className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                  activeExecId === ex.execution_id
                    ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {ex.execution_id} · {ex.status} ({ex.progress_percent}%)
              </button>
            ))}
          </div>
        )}
      </div>

      {session && (
        <>
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-indigo-600" />
                  <span className="font-mono text-xs font-semibold text-slate-700">{session.execution_id}</span>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-bold text-indigo-700">
                    {session.status}
                  </span>
                </div>
                <p className="mt-1 text-sm font-medium text-slate-900">{session.original_objective}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {session.status === "RUNNING" && (
                  <button
                    type="button"
                    onClick={() => executionService.pause(session.execution_id).then(() => loadDetail(session.execution_id))}
                    className="inline-flex items-center gap-1 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    <Pause className="h-3.5 w-3.5" /> Pause
                  </button>
                )}
                {session.status === "PAUSED" && (
                  <button
                    type="button"
                    onClick={() => executionService.resume(session.execution_id).then(() => loadDetail(session.execution_id))}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    <Play className="h-3.5 w-3.5" /> Resume
                  </button>
                )}
                {["READY", "RUNNING", "PAUSED", "WAITING_FOR_APPROVAL"].includes(session.status) && (
                  <button
                    type="button"
                    onClick={() => executionService.cancel(session.execution_id).then(() => loadDetail(session.execution_id))}
                    className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Cancel
                  </button>
                )}
              </div>
            </div>
            <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div className="h-full bg-indigo-600 transition-all" style={{ width: `${session.progress_percent}%` }} />
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {tasks.map((t) => (
              <div key={t.task_execution_id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs font-bold text-white">
                    {t.plan_task_id}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                    {t.state}
                  </span>
                </div>
                <p className="mt-2 text-sm font-semibold text-slate-900">{t.description}</p>
                <div className="mt-1 text-xs text-slate-500">
                  Agent: {t.agent_name || "Unassigned"} · Attempts: {t.attempt_count}
                  {t.duration_ms !== null ? ` · ${t.duration_ms}ms` : ""}
                </div>
                {t.output_summary && (
                  <p className="mt-2 rounded-lg bg-slate-50 p-2 text-xs text-slate-700">{t.output_summary}</p>
                )}
              </div>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-2 text-sm font-semibold text-slate-900">Tool Calls ({toolCalls.length})</h3>
              <div className="max-h-52 space-y-1.5 overflow-y-auto text-xs">
                {toolCalls.map((tc) => (
                  <div key={tc.tool_call_id} className="rounded bg-slate-50 p-2">
                    <b>{tc.tool_name}</b> ({tc.agent_id}) — {tc.status}
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-2 text-sm font-semibold text-slate-900">Agent Messages ({messages.length})</h3>
              <div className="max-h-52 space-y-1.5 overflow-y-auto text-xs">
                {messages.map((m) => (
                  <div key={m.message_id} className="rounded bg-slate-50 p-2">
                    {m.sender_agent_id} → {m.receiver_agent_id} [{m.message_type}]
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-2 text-sm font-semibold text-slate-900">Artifacts ({artifacts.length})</h3>
              <div className="max-h-52 space-y-1.5 overflow-y-auto text-xs">
                {artifacts.map((a) => (
                  <div key={a.artifact_id} className="flex items-center justify-between rounded bg-slate-50 p-2">
                    <span className="truncate">{a.file_name}</span>
                    <a
                      href={executionService.artifactDownloadUrl(a.artifact_id)}
                      className="inline-flex items-center gap-1 font-semibold text-indigo-600"
                    >
                      <Download className="h-3 w-3" /> Save
                    </a>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {report && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900">Final Execution Report</h2>
              <p className="mt-1 text-sm text-slate-700">{report.executive_summary}</p>
            </div>
          )}

          {events.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-2 text-sm font-semibold text-slate-900">Event Log ({events.length})</h3>
              <div className="max-h-40 space-y-1 overflow-y-auto text-xs text-slate-600">
                {events.map((ev) => (
                  <div key={ev.event_id}>
                    <span className="font-mono font-semibold text-indigo-700">{ev.event_type}</span> — {ev.message}
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
