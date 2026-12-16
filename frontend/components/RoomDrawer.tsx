"use client";

import { useEffect, useState } from "react";
import { Bot, Users, X } from "lucide-react";
import type { AgentDefinition } from "@/types/planning";

interface RoomDrawerProps {
  open: boolean;
  agents: AgentDefinition[];
  onClose: () => void;
  onCreate: (input: { name: string; topic: string; member_agent_ids: string[] }) => Promise<void>;
}

export function RoomDrawer({ open, agents, onClose, onCreate }: RoomDrawerProps) {
  const [name, setName] = useState("");
  const [topic, setTopic] = useState("");
  const [selectedAgents, setSelectedAgents] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setName("");
      setTopic("");
      setSelectedAgents([]);
      setError(null);
    }
  }, [open]);

  if (!open) return null;

  function toggleAgent(agentId: string) {
    setSelectedAgents((current) => current.includes(agentId) ? current.filter((id) => id !== agentId) : [...current, agentId]);
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError("Enter a name for this workspace.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onCreate({ name: name.trim(), topic: topic.trim(), member_agent_ids: selectedAgents });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create this workspace.");
    } finally {
      setSaving(false);
    }
  }

  return <div className="fixed inset-0 z-50 flex justify-end">
    <button type="button" aria-label="Close new workspace panel" onClick={onClose} className="absolute inset-0 bg-slate-950/35 backdrop-blur-[2px]" />
    <aside role="dialog" aria-modal="true" aria-labelledby="room-drawer-title" className="relative flex h-full w-full max-w-[440px] flex-col border-l border-slate-200 bg-white shadow-2xl">
      <header className="flex items-center justify-between border-b border-slate-100 px-5 py-4 sm:px-6">
        <div><div className="text-[10px] font-bold uppercase tracking-[0.15em] text-blue-600">Workforce Operations</div><h2 id="room-drawer-title" className="mt-1 text-lg font-bold text-slate-950">New Room</h2></div>
        <button type="button" onClick={onClose} aria-label="Close" className="rounded-full p-2 text-slate-500 hover:bg-slate-100"><X className="h-5 w-5" /></button>
      </header>
      <form onSubmit={submit} className="flex min-h-0 flex-1 flex-col">
        <div className="flex-1 space-y-5 overflow-y-auto p-5 sm:p-6">
          <div><label htmlFor="room-name" className="mb-1.5 block text-xs font-semibold text-slate-700">Name</label><input id="room-name" autoFocus value={name} onChange={(event) => setName(event.target.value)} maxLength={100} placeholder="e.g. Market Research" className="w-full rounded-xl border border-slate-200 px-3.5 py-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-400 focus:ring-4 focus:ring-blue-100/70" /></div>
          <div><label htmlFor="room-topic" className="mb-1.5 block text-xs font-semibold text-slate-700">Topic <span className="font-normal text-slate-400">(optional)</span></label><textarea id="room-topic" rows={3} maxLength={500} value={topic} onChange={(event) => setTopic(event.target.value)} placeholder="What should these agents work on together?" className="w-full resize-y rounded-xl border border-slate-200 px-3.5 py-3 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-400 focus:ring-4 focus:ring-blue-100/70" /><p className="mt-1 text-[11px] text-slate-500">Agents can use the topic as routing context when this workspace is selected.</p></div>
          <section>
            <div className="mb-2 flex items-center justify-between"><div className="text-xs font-semibold text-slate-700">Members</div><span className="inline-flex items-center gap-1 text-[11px] text-slate-500"><Users className="h-3.5 w-3.5" />{selectedAgents.length} selected</span></div>
            <div className="space-y-1 rounded-2xl border border-slate-200 p-1.5">
              {agents.map((agent) => {
                const checked = selectedAgents.includes(agent.agent_id);
                return <button key={agent.agent_id} type="button" aria-pressed={checked} onClick={() => toggleAgent(agent.agent_id)} className={`flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left transition ${checked ? "bg-blue-50" : "hover:bg-slate-50"}`}>
                  <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-white ${checked ? "bg-blue-600" : "bg-slate-400"}`}><Bot className="h-4 w-4" /></span>
                  <span className="min-w-0 flex-1"><span className="block truncate text-sm font-semibold text-slate-800">{agent.agent_name}</span><span className="mt-0.5 block truncate text-xs text-slate-500">{agent.supported_task_types[0]?.replace(/_/g, " ") || "AI specialist"}</span></span>
                  <span className={`flex h-5 w-5 items-center justify-center rounded-full border ${checked ? "border-blue-600 bg-blue-600 text-white" : "border-slate-300 bg-white"}`}>{checked && <span className="text-[11px] leading-none">✓</span>}</span>
                </button>;
              })}
              {agents.length === 0 && <div className="p-5 text-center text-xs text-slate-500">No agents are available yet.</div>}
            </div>
          </section>
          {error && <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-700">{error}</div>}
        </div>
        <footer className="border-t border-slate-100 bg-slate-50/80 p-4 sm:px-6"><button type="submit" disabled={saving || !name.trim()} className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:shadow-md disabled:cursor-not-allowed disabled:opacity-50">{saving ? "Creating workspace…" : "Create room"}</button></footer>
      </form>
    </aside>
  </div>;
}
