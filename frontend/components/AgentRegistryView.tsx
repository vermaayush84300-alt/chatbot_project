"use client";

import { Bot, Plus, ShieldCheck } from "lucide-react";
import { useState } from "react";
import type { AgentAvailability, AgentDefinition } from "@/types/planning";

interface AgentRegistryViewProps {
  agents: AgentDefinition[];
  onToggleAvailability: (agentId: string, nextStatus: AgentAvailability) => Promise<void>;
  onRegisterAgent: (payload: {
    agent_name: string;
    description: string;
    capabilities: string[];
    supported_task_types: string[];
    expected_output: string;
  }) => Promise<AgentDefinition | null>;
}

export function AgentRegistryView({
  agents,
  onToggleAvailability,
  onRegisterAgent,
}: AgentRegistryViewProps) {
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [caps, setCaps] = useState("");
  const [types, setTypes] = useState("");
  const [output, setOutput] = useState("Structured deliverable");
  const [showForm, setShowForm] = useState(false);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    const res = await onRegisterAgent({
      agent_name: name,
      description: desc,
      capabilities: caps
        .split(",")
        .map((c) => c.trim())
        .filter(Boolean),
      supported_task_types: types
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
      expected_output: output,
    });
    if (res) {
      setName("");
      setDesc("");
      setCaps("");
      setTypes("");
      setShowForm(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Dynamic Agent Registry</h1>
          <p className="text-sm text-slate-600">
            Capability definitions, availability status, permissions, and assigned task counts used by the planning engine.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" /> Register Agent
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-semibold text-slate-900">Register New Planning Agent</h2>
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Agent Name</label>
              <input
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., Legal Compliance Specialist"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                Capabilities (comma-separated)
              </label>
              <input
                type="text"
                required
                value={caps}
                onChange={(e) => setCaps(e.target.value)}
                placeholder="legal_compliance_audit, patent_filing"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">Description</label>
              <input
                type="text"
                required
                value={desc}
                onChange={(e) => setDesc(e.target.value)}
                placeholder="Evaluates regulatory compliance and IP filings."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-600">
                Supported Task Types (comma-separated)
              </label>
              <input
                type="text"
                value={types}
                onChange={(e) => setTypes(e.target.value)}
                placeholder="legal_audit"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="mt-4 flex gap-2">
            <button
              type="submit"
              className="rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Save Agent
            </button>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-medium text-slate-700"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {agents.map((agent) => (
          <div key={agent.agent_id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-indigo-600">
                  <Bot className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{agent.agent_name}</h3>
                  <div className="font-mono text-[11px] text-slate-500">{agent.agent_id}</div>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                  Assigned: {agent.assigned_task_count}
                </span>
                <select
                  value={agent.availability}
                  onChange={(e) =>
                    onToggleAvailability(agent.agent_id, e.target.value as AgentAvailability)
                  }
                  className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold outline-none ${
                    agent.availability === "active"
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : agent.availability === "busy"
                        ? "border-amber-200 bg-amber-50 text-amber-700"
                        : "border-rose-200 bg-rose-50 text-rose-700"
                  }`}
                >
                  <option value="active">active</option>
                  <option value="busy">busy</option>
                  <option value="inactive">inactive</option>
                </select>
              </div>
            </div>

            <p className="mt-3 text-xs leading-relaxed text-slate-600">{agent.description}</p>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {agent.capabilities.map((cap) => (
                <span
                  key={cap}
                  className="rounded-md bg-indigo-50 px-2 py-0.5 font-mono text-[11px] font-medium text-indigo-700"
                >
                  {cap}
                </span>
              ))}
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
              <span>Task types: {agent.supported_task_types.join(", ")}</span>
              <span className="inline-flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5 text-slate-400" />
                {agent.permissions.join(", ")}
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
