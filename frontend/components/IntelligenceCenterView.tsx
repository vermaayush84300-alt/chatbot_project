"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, Award, CheckCircle2, FlaskConical, Play, RefreshCw, TrendingUp } from "lucide-react";
import { API_BASE_URL } from "@/services/api";
import { ProviderCenter } from "@/components/ProviderCenter";

interface EvalAnalytics {
  total_executions: number;
  total_agent_evaluations: number;
  total_benchmarks: number;
  total_feedback: number;
  open_failures: number;
  pending_improvements: number;
}

interface RecommendationItem {
  recommendation_id: string;
  target_component: string;
  problem: string;
  expected_benefit: string;
  status: string;
  regression_passed: boolean;
}

interface BenchmarkItem {
  benchmark_id: string;
  name: string;
  category: string;
  difficulty: string;
}

interface QualityEvidence {
  contract_version: string;
  total_events: number;
  failed_events: number;
  modules: Array<{ module_id: string; event_count: number; component_count: number }>;
  recent: Array<{
    evidence_id: string;
    module_id: string;
    component_id: string;
    operation_type: string;
    event_type: string;
    validation_status: string;
    actual_outcome: string;
    execution_id: string | null;
    task_id: string | null;
    agent_id: string | null;
    correlation_id: string;
    timestamp: string;
  }>;
}

export function IntelligenceCenterView() {
  const [analytics, setAnalytics] = useState<EvalAnalytics | null>(null);
  const [benchmarks, setBenchmarks] = useState<BenchmarkItem[]>([]);
  const [recs, setRecs] = useState<RecommendationItem[]>([]);
  const [qualityEvidence, setQualityEvidence] = useState<QualityEvidence | null>(null);
  const [bmName, setBmName] = useState("");
  const [bmInstr, setBmInstr] = useState("");
  const [runResult, setRunResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [aRes, bRes, rRes, eRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/v1/evaluations/analytics`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/benchmarks`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/optimization/recommendations`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/evaluations/evidence`, { cache: "no-store" }),
      ]);
      if (aRes.ok) setAnalytics(await aRes.json());
      if (bRes.ok) setBenchmarks(await bRes.json());
      if (rRes.ok) setRecs(await rRes.json());
      if (eRes.ok) setQualityEvidence(await eRes.json());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load Intelligence Center.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleCreateBenchmark(e: React.FormEvent) {
    e.preventDefault();
    if (!bmName.trim() || !bmInstr.trim()) return;
    await fetch(`${API_BASE_URL}/api/v1/benchmarks`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: bmName, instruction: bmInstr, expected_agents: ["market_researcher"] }),
    });
    setBmName("");
    setBmInstr("");
    loadAll();
  }

  async function handleRunBenchmark(id: string) {
    const res = await fetch(`${API_BASE_URL}/api/v1/benchmarks/${encodeURIComponent(id)}/run`, { method: "POST" });
    if (res.ok) {
      const data = await res.json();
      setRunResult(`Benchmark ${data.benchmark_id}: passed=${data.passed}, dag_valid=${data.dag_valid}, match=${data.agent_match_rate}, ${data.duration_ms}ms`);
    }
  }

  async function handleApproveRec(id: string) {
    await fetch(`${API_BASE_URL}/api/v1/improvements/${encodeURIComponent(id)}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer: "Human Reviewer" }),
    });
    loadAll();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <TrendingUp className="h-5 w-5 text-indigo-600" /> Module 5 · Evaluation, Benchmarks & Self-Improvement
          </h1>
          <p className="text-sm text-slate-600">
            Measure agent reliability, run repeatable benchmarks, analyze failures, and govern approved optimizations.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
      </div>

      <ProviderCenter />

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>
      )}
      {runResult && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-semibold text-emerald-800">
          {runResult}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Evaluated Executions</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_executions ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Benchmarks</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_benchmarks ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Feedback Records</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_feedback ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Pending Improvements</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.pending_improvements ?? 0}</div>
        </div>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Activity className="h-4 w-4 text-indigo-600" /> Cross-module quality evidence
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Stored operation evidence from Modules 1–4 · shared contract v{qualityEvidence?.contract_version ?? "—"}
            </p>
          </div>
          <div className="flex gap-5 text-right text-xs">
            <div><div className="font-semibold text-slate-500">Evidence events</div><div className="mt-1 text-lg font-bold text-slate-900">{qualityEvidence?.total_events ?? "—"}</div></div>
            <div><div className="font-semibold text-slate-500">Failed checks</div><div className="mt-1 text-lg font-bold text-rose-700">{qualityEvidence?.failed_events ?? "—"}</div></div>
          </div>
        </div>

        {!qualityEvidence ? (
          <p className="mt-5 rounded-lg bg-slate-50 p-4 text-xs text-slate-500">Loading evidence records…</p>
        ) : (
          <>
            <div className="mt-5 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {qualityEvidence.modules.map((module) => {
                const label = module.module_id.replace("module_", "Module ");
                return (
                  <div key={module.module_id} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                    <div className="text-xs font-semibold text-slate-700">{label}</div>
                    <div className="mt-2 flex items-baseline gap-1.5">
                      <span className="text-xl font-bold text-slate-900">{module.event_count}</span>
                      <span className="text-[11px] text-slate-500">events</span>
                    </div>
                    <div className="mt-1 text-[11px] text-slate-500">{module.component_count} reporting components</div>
                  </div>
                );
              })}
            </div>

            <div className="mt-5">
              <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">Recent evidence</h3>
              {qualityEvidence.recent.length === 0 ? (
                <div className="rounded-lg border border-dashed border-slate-300 px-4 py-6 text-center text-xs text-slate-500">
                  No evidence has been recorded yet. New planning, tool, memory, and integration operations will appear here.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[620px] text-left text-xs">
                    <thead className="text-[10px] uppercase tracking-wide text-slate-400">
                      <tr><th className="pb-2 pr-3">Module / component</th><th className="pb-2 pr-3">Event</th><th className="pb-2 pr-3">Outcome</th><th className="pb-2">Recorded</th></tr>
                    </thead>
                    <tbody>
                      {qualityEvidence.recent.slice(0, 8).map((event) => (
                        <tr key={event.evidence_id} className="border-t border-slate-100">
                          <td className="py-2 pr-3"><div className="font-semibold text-slate-700">{event.module_id.replace("module_", "Module ")}</div><div className="text-slate-500">{event.component_id}</div></td>
                          <td className="py-2 pr-3 text-slate-600">{event.event_type}</td>
                          <td className="py-2 pr-3"><span className={`rounded-full px-2 py-1 font-semibold ${["failed", "invalid", "error"].includes(event.validation_status) ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>{event.actual_outcome}</span></td>
                          <td className="py-2 text-slate-500">{new Date(event.timestamp).toLocaleString()}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <FlaskConical className="h-4 w-4 text-indigo-600" /> Benchmark Laboratory
          </h2>
          <form onSubmit={handleCreateBenchmark} className="mb-4 space-y-2.5">
            <input
              type="text"
              required
              value={bmName}
              onChange={(e) => setBmName(e.target.value)}
              placeholder="Benchmark name..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              type="text"
              required
              value={bmInstr}
              onChange={(e) => setBmInstr(e.target.value)}
              placeholder="Benchmark instruction..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white">
              Create Benchmark
            </button>
          </form>

          <div className="space-y-2 text-xs">
            {benchmarks.map((b) => (
              <div key={b.benchmark_id} className="flex items-center justify-between rounded-lg bg-slate-50 p-3">
                <div>
                  <div className="font-semibold text-slate-900">{b.name}</div>
                  <div className="text-slate-500">{b.category} · {b.difficulty}</div>
                </div>
                <button
                  type="button"
                  onClick={() => handleRunBenchmark(b.benchmark_id)}
                  className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 font-semibold text-white"
                >
                  <Play className="h-3 w-3" /> Run
                </button>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <Award className="h-4 w-4 text-emerald-600" /> Improvement Approvals ({recs.length})
          </h2>
          {recs.length === 0 ? (
            <p className="text-xs text-slate-500">No improvement recommendations yet.</p>
          ) : (
            <div className="space-y-2.5 text-xs">
              {recs.map((r) => (
                <div key={r.recommendation_id} className="rounded-xl border border-slate-200 p-3">
                  <div className="flex items-center justify-between font-semibold">
                    <span>{r.target_component}</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5">{r.status}</span>
                  </div>
                  <p className="mt-1 text-slate-600">{r.problem} → {r.expected_benefit}</p>
                  {r.status === "APPROVAL_PENDING" && (
                    <button
                      type="button"
                      onClick={() => handleApproveRec(r.recommendation_id)}
                      className="mt-2 inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
