"use client";

import { ArrowRight, Bot, CheckCircle2, Clock, Database, FileText, Sparkles } from "lucide-react";
import type { AgentDefinition, DatasetSummary, HealthStatus, NavSection, PlanSummary } from "@/types/planning";

interface DashboardViewProps {
  health: HealthStatus | null;
  datasets: DatasetSummary | null;
  agents: AgentDefinition[];
  plans: PlanSummary[];
  onNavigate: (section: NavSection) => void;
  onOpenPlan: (planId: string) => void;
}

export function DashboardView({
  health,
  datasets,
  agents,
  plans,
  onNavigate,
  onOpenPlan,
}: DashboardViewProps) {
  const activeAgents = agents.filter((a) => a.availability === "active").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700">
            <Sparkles className="h-3.5 w-3.5" /> Module 1 · Intelligent Chief of Staff
          </span>
          <h1 className="mt-2.5 text-2xl font-bold tracking-tight text-slate-900">
            Multi-Agent Planning & Governance Control Center
          </h1>
          <p className="mt-1 max-w-2xl text-sm text-slate-600">
            Transform natural-language business requests into validated, dependency-aware multi-agent execution plans
            with human-in-the-loop review before downstream execution.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onNavigate("workspace")}
          className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700"
        >
          New Planning Request <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-500">
            <span>Chief of Staff Status</span>
            <CheckCircle2 className={`h-4 w-4 ${health?.status === "ok" ? "text-emerald-600" : "text-rose-500"}`} />
          </div>
          <div className="mt-3 text-2xl font-bold text-slate-900">
            {health?.status === "ok" ? "Operational" : "Offline"}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Mode: {health?.llm_available ? `LLM (${health.llm_provider_configured})` : "Deterministic Fallback"}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-500">
            <span>Total Generated Plans</span>
            <FileText className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-3 text-2xl font-bold text-slate-900">{health?.total_plans ?? plans.length}</div>
          <p className="mt-1 text-xs text-slate-500">Persisted in SQLite database</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-500">
            <span>Pending Approvals</span>
            <Clock className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-3 text-2xl font-bold text-slate-900">{health?.pending_approvals ?? 0}</div>
          <p className="mt-1 text-xs text-slate-500">Awaiting human review or approval</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-500">
            <span>Available Agents</span>
            <Bot className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-3 text-2xl font-bold text-slate-900">
            {activeAgents} / {agents.length}
          </div>
          <p className="mt-1 text-xs text-slate-500">Active planning specialists in registry</p>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-semibold text-slate-900">Recent Planning History</h2>
            <button
              type="button"
              onClick={() => onNavigate("history")}
              className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
            >
              View all →
            </button>
          </div>
          {plans.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center">
              <p className="text-sm font-medium text-slate-700">No execution plans generated yet.</p>
              <p className="mt-1 text-xs text-slate-500">
                Submit a natural-language instruction in the Chief of Staff workspace to create your first plan.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {plans.slice(0, 5).map((plan) => (
                <div key={plan.plan_id} className="flex items-center justify-between gap-4 py-3.5">
                  <div className="min-w-0 flex-1">
                    <button
                      type="button"
                      onClick={() => onOpenPlan(plan.plan_id)}
                      className="block w-full truncate text-left text-sm font-semibold text-slate-900 hover:text-indigo-600"
                    >
                      {plan.goal}
                    </button>
                    <div className="mt-0.5 text-xs text-slate-500">
                      {plan.plan_id} · {plan.task_count} tasks · {plan.domain.replace(/_/g, " ")} ·{" "}
                      {new Date(plan.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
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
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="mb-4 flex items-center gap-2">
            <Database className="h-4 w-4 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">Research & Evaluation Datasets</h2>
          </div>
          {datasets?.taskbench ? (
            <div className="space-y-3 text-xs text-slate-600">
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="font-semibold text-slate-900">Microsoft TaskBench (Normalized)</div>
                <div className="mt-1">
                  Valid records:{" "}
                  <span className="font-semibold text-slate-900">
                    {datasets.taskbench.total_valid_normalized_records.toLocaleString()}
                  </span>{" "}
                  / {datasets.taskbench.total_raw_records.toLocaleString()}
                </div>
                <div className="mt-1">
                  DAG valid: {datasets.taskbench.dag_valid_count.toLocaleString()} · Parallel graphs:{" "}
                  {datasets.taskbench.parallel_branch_count.toLocaleString()}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="font-semibold text-slate-900">OpenCrewBot Evaluation Suite</div>
                <div className="mt-1">
                  Curated scenarios:{" "}
                  <span className="font-semibold text-slate-900">{datasets.evaluation.scenario_count}</span>
                </div>
                <div className="mt-1 text-slate-500">
                  Separate from TaskBench; covers business planning, agent selection, and DAG dependencies.
                </div>
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-xs text-slate-500">
              TaskBench has not been processed yet. Run <code className="font-mono">python scripts/download_dataset.py</code>.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
