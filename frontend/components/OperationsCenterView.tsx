"use client";

import { useCallback, useEffect, useState } from "react";
import { Database, Lock, RefreshCw, Server, ShieldAlert } from "lucide-react";
import { API_BASE_URL } from "@/services/api";

interface OpsHealth {
  status: string;
  database: string;
  queued_jobs: number;
  open_alerts: number;
  total_backups: number;
}

interface BackupItem {
  backup_id: string;
  size_bytes: number;
  verified: boolean;
  created_at: string;
}

interface AuditItem {
  id: number;
  actor: string;
  role: string;
  action: string;
  resource: string;
  decision: string;
  reason: string;
}

export function OperationsCenterView() {
  const [health, setHealth] = useState<OpsHealth | null>(null);
  const [backups, setBackups] = useState<BackupItem[]>([]);
  const [audits, setAudits] = useState<AuditItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [hRes, bRes, aRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/v1/ops/health`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/ops/backups`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/security/audit`, { cache: "no-store" }),
      ]);
      if (hRes.ok) setHealth(await hRes.json());
      if (bRes.ok) setBackups(await bRes.json());
      if (aRes.ok) setAudits(await aRes.json());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load Operations Center.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleCreateBackup() {
    await fetch(`${API_BASE_URL}/api/v1/ops/backups`, { method: "POST" });
    loadAll();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <Server className="h-5 w-5 text-indigo-600" /> Modules 6 & 7 · Security & Platform Operations
          </h1>
          <p className="text-sm text-slate-600">
            RBAC policy enforcement, append-only security audit, SQLite backups, job queue, and platform health.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleCreateBackup}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Database className="h-3.5 w-3.5" /> Create DB Backup
          </button>
          <button
            type="button"
            onClick={loadAll}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Platform Status</div>
          <div className="mt-2 text-2xl font-bold text-emerald-700">{health?.status?.toUpperCase() || "UNKNOWN"}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Queued Jobs</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{health?.queued_jobs ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase text-slate-500">
            <span>Open Alerts</span>
            <ShieldAlert className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{health?.open_alerts ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Verified Backups</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{health?.total_backups ?? 0}</div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <Database className="h-4 w-4 text-indigo-600" /> Database Backups ({backups.length})
          </h2>
          {backups.length === 0 ? (
            <p className="text-xs text-slate-500">No backups created yet.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {backups.map((b) => (
                <div key={b.backup_id} className="flex items-center justify-between rounded-lg bg-slate-50 p-3">
                  <span className="font-mono font-semibold text-slate-800">{b.backup_id}</span>
                  <span className="text-slate-600">{b.size_bytes} bytes · {b.verified ? "Verified" : "Unverified"}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <Lock className="h-4 w-4 text-emerald-600" /> Security Audit Log ({audits.length})
          </h2>
          {audits.length === 0 ? (
            <p className="text-xs text-slate-500">No security audit events recorded yet.</p>
          ) : (
            <div className="max-h-64 space-y-2 overflow-y-auto text-xs">
              {audits.map((a) => (
                <div key={a.id} className="rounded-lg bg-slate-50 p-2.5">
                  <span className="font-semibold text-slate-900">{a.actor}</span> ({a.role}) · {a.action} →{" "}
                  <span className={a.decision === "ALLOW" ? "font-bold text-emerald-700" : "font-bold text-rose-700"}>
                    {a.decision}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
