"use client";

import { ExternalLink } from "lucide-react";
import { useState } from "react";
import type { PlanSummary } from "@/types/planning";

interface HistoryViewProps {
  plans: PlanSummary[];
  onOpenPlan: (planId: string) => void;
}

export function HistoryView({ plans, onOpenPlan }: HistoryViewProps) {
  const [statusFilter, setStatusFilter] = useState("all");

  const filtered =
    statusFilter === "all" ? plans : plans.filter((plan) => plan.status === statusFilter);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Planning History</h1>
          <p className="text-sm text-slate-600">
            All persisted Chief of Staff execution plans stored in SQLite with their review states.
          </p>
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800"
        >
          <option value="all">All statuses ({plans.length})</option>
          <option value="plan_created">plan_created</option>
          <option value="edited">edited</option>
          <option value="approved">approved</option>
          <option value="rejected">rejected</option>
          <option value="invalid">invalid</option>
        </select>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
          No planning records match the current filter.
        </div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Plan ID</th>
                  <th className="px-5 py-3.5">Goal</th>
                  <th className="px-5 py-3.5">Tasks</th>
                  <th className="px-5 py-3.5">Priority</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5">Created</th>
                  <th className="px-5 py-3.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((plan) => (
                  <tr key={plan.plan_id} className="hover:bg-slate-50/80">
                    <td className="px-5 py-3.5 font-mono text-xs text-slate-700">{plan.plan_id}</td>
                    <td className="max-w-md truncate px-5 py-3.5 font-medium text-slate-900">
                      {plan.goal}
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-600">{plan.task_count}</td>
                    <td className="px-5 py-3.5 text-xs font-semibold uppercase text-slate-700">
                      {plan.priority}
                    </td>
                    <td className="px-5 py-3.5">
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
                    </td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">
                      {new Date(plan.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => onOpenPlan(plan.plan_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                      >
                        Open <ExternalLink className="h-3 w-3" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
