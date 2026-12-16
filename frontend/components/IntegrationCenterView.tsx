"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Plug, RefreshCw, ShieldCheck, XCircle } from "lucide-react";
import { API_BASE_URL } from "@/services/api";

interface IntegrationItem {
  integration_id: string;
  provider: string;
  display_name: string;
  category: string;
  description: string;
  connection_status: string;
  health_status: string;
  masked_credential: string | null;
}

interface ApprovalItem {
  approval_id: string;
  action_id: string;
  agent_id: string;
  integration_id: string;
  operation_id: string;
  risk_level: string;
  reason: string;
  status: string;
}

interface ActionItem {
  action_id: string;
  integration_id: string;
  operation_id: string;
  agent_id: string;
  risk_level: string;
  status: string;
  error_message: string | null;
}

export function IntegrationCenterView() {
  const [integrations, setIntegrations] = useState<IntegrationItem[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [actions, setActions] = useState<ActionItem[]>([]);
  const [tokenInputs, setTokenInputs] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [iRes, apRes, acRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/v1/integrations`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/approvals`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/actions`, { cache: "no-store" }),
      ]);
      if (iRes.ok) setIntegrations(await iRes.json());
      if (apRes.ok) setApprovals(await apRes.json());
      if (acRes.ok) setActions(await acRes.json());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load Integration Center.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleConnect(id: string) {
    const secret = tokenInputs[id] || "";
    await fetch(`${API_BASE_URL}/api/v1/integrations/${encodeURIComponent(id)}/connect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ credential_secret: secret }),
    });
    setTokenInputs((prev) => ({ ...prev, [id]: "" }));
    loadAll();
  }

  async function handleDisconnect(id: string) {
    await fetch(`${API_BASE_URL}/api/v1/integrations/${encodeURIComponent(id)}/disconnect`, {
      method: "POST",
    });
    loadAll();
  }

  async function handleDecision(approvalId: string, approve: boolean) {
    await fetch(
      `${API_BASE_URL}/api/v1/approvals/${encodeURIComponent(approvalId)}/${approve ? "approve" : "reject"}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reviewer: "Human Reviewer", comment: approve ? "Approved in Integration Center" : "Rejected" }),
      },
    );
    loadAll();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <Plug className="h-5 w-5 text-indigo-600" /> Module 4 · Integration Center & External Actions
          </h1>
          <p className="text-sm text-slate-600">
            Connect authorized external providers, enforce deterministic permissions, and approve sensitive actions.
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

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>
      )}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {integrations.map((item) => (
          <div key={item.integration_id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-slate-900">{item.display_name}</h2>
                <div className="text-[11px] text-slate-500">{item.category} · {item.provider}</div>
              </div>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  item.connection_status === "connected"
                    ? "bg-emerald-50 text-emerald-700"
                    : "bg-slate-100 text-slate-600"
                }`}
              >
                {item.connection_status}
              </span>
            </div>
            <p className="mt-2 text-xs text-slate-600">{item.description}</p>
            {item.masked_credential && (
              <div className="mt-2 font-mono text-[11px] text-slate-500">Credential: {item.masked_credential}</div>
            )}
            <div className="mt-3 flex gap-2">
              {item.connection_status !== "connected" ? (
                <>
                  <input
                    type="password"
                    value={tokenInputs[item.integration_id] || ""}
                    onChange={(e) => setTokenInputs((prev) => ({ ...prev, [item.integration_id]: e.target.value }))}
                    placeholder="API Key / Token"
                    className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                  <button
                    type="button"
                    onClick={() => handleConnect(item.integration_id)}
                    className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    Connect
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => handleDisconnect(item.integration_id)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Disconnect
                </button>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
            <ShieldCheck className="h-4 w-4 text-amber-600" /> External Action Approvals ({approvals.length})
          </h2>
          {approvals.length === 0 ? (
            <p className="text-xs text-slate-500">No pending or historical external action approvals.</p>
          ) : (
            <div className="space-y-2.5 text-xs">
              {approvals.map((ap) => (
                <div key={ap.approval_id} className="rounded-xl border border-slate-200 p-3">
                  <div className="flex items-center justify-between font-semibold">
                    <span>{ap.operation_id} ({ap.agent_id})</span>
                    <span className="rounded bg-slate-100 px-2 py-0.5">{ap.status}</span>
                  </div>
                  <p className="mt-1 text-slate-600">{ap.reason}</p>
                  {ap.status === "PENDING" && (
                    <div className="mt-2 flex gap-2">
                      <button
                        type="button"
                        onClick={() => handleDecision(ap.approval_id, true)}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDecision(ap.approval_id, false)}
                        className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1 text-xs font-semibold text-white"
                      >
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="mb-3 text-sm font-bold text-slate-900">External Action Monitor ({actions.length})</h2>
          {actions.length === 0 ? (
            <p className="text-xs text-slate-500">No external actions recorded yet.</p>
          ) : (
            <div className="max-h-72 space-y-2 overflow-y-auto text-xs">
              {actions.map((ac) => (
                <div key={ac.action_id} className="rounded-lg bg-slate-50 p-3">
                  <div className="flex justify-between font-semibold text-slate-800">
                    <span>{ac.operation_id} ({ac.agent_id})</span>
                    <span>{ac.status}</span>
                  </div>
                  {ac.error_message && <div className="mt-1 text-rose-600">{ac.error_message}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
