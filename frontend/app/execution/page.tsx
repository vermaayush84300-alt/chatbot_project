"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Activity, ArrowLeft, Play, Rocket } from "lucide-react";
import { chiefOfStaffApi } from "@/services/api";
import { executionService } from "@/services/executionService";
import type { ExecutionSession } from "@/types/execution";
import type { PlanSummary } from "@/types/planning";

export default function ExecutionDashboardPage() {
  const [executions, setExecutions] = useState<ExecutionSession[]>([]);
  const [plans, setPlans] = useState<PlanSummary[]>([]);
  const [analytics, setAnalytics] = useState<{
    total_executions: number;
    total_tasks: number;
    total_tool_calls: number;
    total_artifacts: number;
  } | null>(null);
  const [selectedPlanId, setSelectedPlanId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function loadAll() {
    try {
      const [execs, planList, stats] = await Promise.all([
        executionService.listExecutions(),
        chiefOfStaffApi.getPlans(),
        executionService.getAnalytics(),
      ]);
      setExecutions(execs);
      const approved = planList.filter((p) => p.status === "approved");
      setPlans(approved);
      if (!selectedPlanId && approved.length > 0) setSelectedPlanId(approved[0].plan_id);
      setAnalytics(stats);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load execution dashboard.");
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleLaunch() {
    if (!selectedPlanId) return;
    setBusy(true);
    setError(null);
    try {
      const created = await executionService.createFromPlan(selectedPlanId);
      await executionService.start(created.execution_id);
      await loadAll();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to launch execution.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="standalone-page min-h-screen bg-slate-50 px-4 py-8 sm:px-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <Link href="/" className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-700">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Chief of Staff (Module 1)
            </Link>
            <h1 className="mt-2 text-2xl font-bold text-slate-900">
              Module 2 · Autonomous Multi-Agent Execution Engine
            </h1>
            <p className="text-sm text-slate-600">
              Launch, monitor, pause/resume, and inspect approved Module 1 plans executed by specialist agents.
            </p>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>
        )}

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="text-xs font-semibold uppercase text-slate-500">Total Executions</div>
            <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_executions ?? 0}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="text-xs font-semibold uppercase text-slate-500">Executed Tasks</div>
            <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_tasks ?? 0}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="text-xs font-semibold uppercase text-slate-500">Tool Invocations</div>
            <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_tool_calls ?? 0}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="text-xs font-semibold uppercase text-slate-500">Generated Artifacts</div>
            <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_artifacts ?? 0}</div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900">
            <Rocket className="h-4 w-4 text-indigo-600" /> Launch Execution from Approved Module 1 Plan
          </h2>
          {plans.length === 0 ? (
            <p className="mt-2 text-sm text-slate-500">
              No approved Module 1 plans available. Approve a plan in Module 1 first.
            </p>
          ) : (
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <select
                value={selectedPlanId}
                onChange={(e) => setSelectedPlanId(e.target.value)}
                className="min-w-[280px] flex-1 rounded-xl border border-slate-300 px-3 py-2.5 text-sm"
              >
                {plans.map((p) => (
                  <option key={p.plan_id} value={p.plan_id}>
                    {p.plan_id} — {p.goal} ({p.task_count} tasks)
                  </option>
                ))}
              </select>
              <button
                type="button"
                disabled={busy || !selectedPlanId}
                onClick={handleLaunch}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
              >
                <Play className="h-4 w-4" /> Initialize & Start
              </button>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="mb-4 flex items-center gap-2 text-base font-semibold text-slate-900">
            <Activity className="h-4 w-4 text-emerald-600" /> Execution Sessions
          </h2>
          {executions.length === 0 ? (
            <p className="text-sm text-slate-500">No execution sessions yet.</p>
          ) : (
            <div className="divide-y divide-slate-100">
              {executions.map((ex) => (
                <div key={ex.execution_id} className="flex flex-wrap items-center justify-between gap-4 py-3.5">
                  <div>
                    <Link
                      href={`/execution/${ex.execution_id}`}
                      className="text-sm font-semibold text-slate-900 hover:text-indigo-600"
                    >
                      {ex.original_objective}
                    </Link>
                    <div className="mt-0.5 text-xs text-slate-500">
                      {ex.execution_id} · Plan: {ex.source_plan_id} · {ex.completed_tasks}/{ex.total_tasks} completed ({ex.progress_percent}%)
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
                      {ex.status}
                    </span>
                    <Link
                      href={`/execution/${ex.execution_id}`}
                      className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                    >
                      Open Console
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
