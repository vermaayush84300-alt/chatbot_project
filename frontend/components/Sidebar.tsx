"use client";

import { useState } from "react";
import {
  Activity, Archive, Bot, Brain, CheckCheck,
  ChevronDown, GitBranch, History, LayoutDashboard, ListTodo, Plug, Shield,
  Sparkles, Users, Plus, MessageSquareText, Settings2, DoorOpen,
} from "lucide-react";
import type { AgentDefinition, HealthStatus, NavSection, WorkspaceRoom } from "@/types/planning";

interface SidebarProps {
  mode: "hub" | "agent";
  section: NavSection;
  selectedAgentId: string | null;
  agents: AgentDefinition[];
  rooms: WorkspaceRoom[];
  selectedRoomId: string | null;
  health: HealthStatus | null;
  onSelectHub: () => void;
  onSelectAgent: (agentId: string) => void;
  onNewChat: () => void;
  onSelectSection: (section: NavSection) => void;
  onSelectRoom: (roomId: string) => void;
  onCreateRoom: () => void;
}

interface WorkspaceNavProps {
  mode: "hub" | "agent";
  section: NavSection;
  onSelectSection: (section: NavSection) => void;
  onSelectChat?: () => void;
}

const AGENT_COLORS = ["bg-blue-600", "bg-emerald-600", "bg-orange-500", "bg-violet-600", "bg-rose-600", "bg-cyan-600", "bg-amber-600", "bg-indigo-600"];
const NAV_ITEMS: { id: NavSection; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "workspace", label: "Chief of Staff & Tasks", icon: Sparkles },
  { id: "agents", label: "Team Builder", icon: Users },
  { id: "memory", label: "Memory", icon: Brain },
  { id: "approval", label: "Approvals", icon: CheckCheck },
  { id: "integrations", label: "Tools & Visuals", icon: Plug },
  { id: "execution", label: "Execution", icon: ListTodo },
  { id: "intelligence", label: "Models & Providers", icon: Activity },
  { id: "dashboard", label: "Overview", icon: LayoutDashboard },
  { id: "operations", label: "Operations", icon: Archive },
  { id: "workflow", label: "Workflow", icon: GitBranch },
];

export function WorkspaceNav({ mode, section, onSelectSection, onSelectChat }: WorkspaceNavProps) {
  const [moreOpen, setMoreOpen] = useState(false);
  const primaryIds: NavSection[] = ["workspace", "agents", "memory", "approval", "integrations", "execution", "intelligence"];
  const primaryItems = NAV_ITEMS.filter(({ id }) => primaryIds.includes(id));
  const moreItems = NAV_ITEMS.filter(({ id }) => !primaryIds.includes(id));
  const mobileValue = mode === "hub" ? section : "";
  return (
    <div className="workspace-nav mx-3 mt-2 min-w-0 rounded-2xl border border-white/80 bg-white/75 px-2 shadow-[0_8px_24px_rgba(37,79,171,0.08)] backdrop-blur-xl sm:mx-5 lg:mx-6">
      <div className="flex min-w-0 items-center gap-2 py-1.5 md:hidden">
        {onSelectChat && <button type="button" onClick={onSelectChat} aria-current={mode === "agent" ? "page" : undefined} aria-label="Chat and bots" className={`flex h-10 w-11 shrink-0 items-center justify-center rounded-xl transition ${mode === "agent" ? "bg-blue-50 text-blue-700" : "text-slate-600 hover:bg-blue-50"}`}><MessageSquareText className="h-4 w-4" /></button>}
        <select aria-label="Workspace section" value={mobileValue} onChange={(event) => { if (event.target.value) onSelectSection(event.target.value as NavSection); }} className="min-w-0 flex-1 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm font-semibold text-slate-700 outline-none focus:border-blue-300">
          <option value="" disabled>Workspace section</option>
          {NAV_ITEMS.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
          <option value="history">History</option>
        </select>
      </div>
      <div className="hidden min-w-0 items-center gap-1 md:flex">
      <nav className="min-w-0 flex-1 flex-nowrap items-center gap-1 overflow-x-auto py-1.5 md:flex" aria-label="Workspace navigation">
        {onSelectChat && <button type="button" onClick={onSelectChat} aria-current={mode === "agent" ? "page" : undefined} className={`group inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-xl px-3 py-2 text-xs font-semibold transition ${mode === "agent" ? "bg-blue-50 text-blue-700 shadow-sm ring-1 ring-blue-100" : "text-slate-600 hover:bg-blue-50 hover:text-blue-700"}`}><MessageSquareText className={`h-4 w-4 ${mode === "agent" ? "text-blue-600" : "text-slate-400 group-hover:text-blue-600"}`} />Chat &amp; Bots</button>}
        {primaryItems.map(({ id, label, icon: Icon }) => {
          const active = mode === "hub" && section === id;
          return <button key={id} type="button" onClick={() => onSelectSection(id)} aria-current={active ? "page" : undefined} className={`group inline-flex shrink-0 items-center gap-2 whitespace-nowrap rounded-xl px-3 py-2 text-xs font-semibold transition-colors ${active ? "bg-blue-50 text-blue-700 shadow-sm ring-1 ring-blue-100" : "text-slate-600 hover:bg-blue-50/70 hover:text-blue-800"}`}>
            <Icon className={`h-4 w-4 ${active ? "text-blue-600" : "text-slate-400 group-hover:text-slate-600"}`} />{label}
          </button>;
        })}
      </nav>
        <div className="relative shrink-0">
          <button type="button" aria-expanded={moreOpen} onClick={() => setMoreOpen((open) => !open)} className={`inline-flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-semibold transition ${moreItems.some(({ id }) => mode === "hub" && section === id) ? "bg-blue-50 text-blue-700" : "text-slate-600 hover:bg-blue-50"}`}>More <ChevronDown className={`h-3.5 w-3.5 transition-transform ${moreOpen ? "rotate-180" : ""}`} /></button>
          {moreOpen && <div className="absolute right-0 top-full z-40 mt-2 w-48 rounded-xl border border-slate-200 bg-white p-1.5 shadow-xl">{moreItems.map(({ id, label, icon: Icon }) => <button key={id} type="button" onClick={() => { onSelectSection(id); setMoreOpen(false); }} className={`flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-xs font-semibold ${section === id && mode === "hub" ? "bg-blue-50 text-blue-700" : "text-slate-600 hover:bg-slate-50"}`}><Icon className="h-4 w-4" />{label}{id === "approval" && <span className="ml-auto h-1.5 w-1.5 rounded-full bg-amber-400" />}</button>)}</div>}
        </div>
      </div>
    </div>
  );
}

export function Sidebar({ mode, section, selectedAgentId, agents, rooms, selectedRoomId, health, onSelectHub, onSelectAgent, onNewChat, onSelectSection, onSelectRoom, onCreateRoom }: SidebarProps) {
  return (
    <aside className="app-sidebar flex max-h-[48dvh] w-full shrink-0 flex-col overflow-y-auto border-b border-blue-100/80 bg-white/80 lg:sticky lg:top-0 lg:h-screen lg:max-h-screen lg:w-[276px] lg:border-b-0 lg:border-r lg:border-blue-100/80">
      <div className="flex items-center justify-between px-5 pb-4 pt-5">
        <button type="button" onClick={onSelectHub} className="flex items-center gap-3 text-left">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-700 text-white shadow-lg shadow-blue-900/15"><Bot className="h-5 w-5" /></span>
          <span><span className="block text-sm font-bold tracking-tight text-slate-950">OpenCrew<span className="text-blue-600">Bot</span></span><span className="mt-0.5 block text-[11px] text-slate-500">Autonomous AI Workforce</span></span>
        </button>
        <span className="rounded-full bg-blue-50 px-2 py-1 text-[10px] font-bold uppercase tracking-wide text-blue-700">2.0</span>
      </div>

      <button type="button" onClick={onNewChat} className="mx-4 mb-5 flex items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-blue-600 via-indigo-600 to-violet-600 px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-600/20 transition hover:-translate-y-0.5 hover:shadow-xl hover:shadow-blue-600/25"><Plus className="h-4 w-4" />New Chat</button>

      <div className="px-3 pb-3">
        <div className="mb-2 flex items-center justify-between px-2 text-[11px] font-bold uppercase tracking-[0.13em] text-slate-500"><span>Workspaces</span><button type="button" onClick={onCreateRoom} aria-label="Create room" title="Create room" className="flex h-7 w-7 items-center justify-center rounded-lg text-slate-500 transition hover:bg-blue-50 hover:text-blue-700"><Plus className="h-4 w-4" /></button></div>
        <div className="rooms-list flex gap-2 overflow-x-auto px-1 pb-1 lg:block lg:space-y-1 lg:overflow-x-hidden lg:px-0">
          {rooms.map((room) => <button key={room.room_id} type="button" onClick={() => onSelectRoom(room.room_id)} className={`flex w-[155px] shrink-0 items-center gap-2.5 rounded-xl px-2.5 py-2.5 text-left transition lg:w-full ${selectedRoomId === room.room_id ? "bg-blue-50 text-blue-900 ring-1 ring-blue-100" : "text-slate-700 hover:bg-slate-50"}`}>
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-700"><DoorOpen className="h-4 w-4" /></span>
            <span className="min-w-0 flex-1"><span className="block truncate text-[13px] font-semibold">{room.name}</span><span className="mt-0.5 block truncate text-[11px] text-slate-500">{room.member_agent_ids.length} {room.member_agent_ids.length === 1 ? "bot" : "bots"}</span></span>
          </button>)}
          {rooms.length === 0 && <div className="flex w-full items-center justify-between rounded-xl border border-dashed border-slate-200 px-3 py-2.5 text-[11px] text-slate-500"><span>No workspaces yet</span><button type="button" onClick={onCreateRoom} className="font-semibold text-blue-700 hover:text-blue-900">Create one</button></div>}
        </div>
      </div>

      <div className="px-3">
        <div className="mb-2 flex items-center justify-between px-2 text-[11px] font-bold uppercase tracking-[0.13em] text-slate-500"><span>Agents</span><span className="rounded-md bg-blue-50 px-1.5 py-0.5 text-[10px] text-blue-700">{agents.length}</span></div>
        <div className="agent-list flex gap-2 overflow-x-auto px-1 pb-3 lg:block lg:space-y-1 lg:overflow-x-hidden lg:px-0 lg:pb-3">
          {agents.map((agent, idx) => {
            const active = mode === "agent" && selectedAgentId === agent.agent_id;
            return <button key={agent.agent_id} type="button" onClick={() => onSelectAgent(agent.agent_id)} className={`flex w-[155px] shrink-0 items-center gap-2.5 rounded-xl px-2.5 py-2.5 text-left transition lg:w-full lg:gap-3 ${active ? "bg-blue-50 text-blue-900 ring-1 ring-blue-100" : "text-slate-700 hover:bg-slate-50"}`}>
              <span className={`relative flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white shadow-sm ${AGENT_COLORS[idx % AGENT_COLORS.length]}`}><Bot className="h-5 w-5" /><span className={`absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-white ${agent.availability === "active" ? "bg-emerald-500" : agent.availability === "busy" ? "bg-amber-400" : "bg-slate-300"}`} /></span>
              <span className="min-w-0 flex-1"><span className="block truncate text-[13px] font-semibold">{agent.agent_name}</span><span className="mt-0.5 block truncate text-[11px] text-slate-500">{agent.supported_task_types[0]?.replace(/_/g, " ") || "specialist"}</span></span>
            </button>;
          })}
        </div>
      </div>

      <div className="mx-4 mt-2 border-t border-slate-100 pt-3">
        <div className="mb-1 px-2 text-[10px] font-bold uppercase tracking-[0.15em] text-slate-400">Workspace</div>
        <button type="button" onClick={() => onSelectSection("history")} aria-current={mode === "hub" && section === "history" ? "page" : undefined} className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm font-medium transition ${mode === "hub" && section === "history" ? "bg-blue-50 text-blue-800" : "text-slate-700 hover:bg-blue-50 hover:text-blue-800"}`}><History className="h-4 w-4 text-slate-400" />History</button>
      </div>

      <div className="mt-auto hidden border-t border-blue-100/80 p-4 lg:block">
        <div className="rounded-xl bg-blue-50/70 p-3">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-700"><span className="inline-flex items-center gap-2"><span className={`h-2 w-2 rounded-full ${health?.status === "ok" ? "bg-emerald-500" : "bg-rose-500"}`} />{health?.status === "ok" ? "Backend connected" : "Backend unavailable"}</span><Shield className="h-3.5 w-3.5 text-slate-400" /></div>
          <div className="mt-1.5 truncate text-[11px] text-slate-500">{health?.llm_available ? `${health.llm_provider_configured} · provider configured` : "AI provider not configured"}</div>
        </div>
        <button type="button" onClick={onSelectHub} className="mt-3 flex w-full items-center gap-2 rounded-lg px-1 py-1 text-left"><span className="flex h-9 w-9 items-center justify-center rounded-full bg-indigo-100 text-xs font-bold text-indigo-700">OC</span><span className="min-w-0 flex-1"><span className="block truncate text-xs font-semibold text-slate-800">OpenCrew workspace</span><span className="block text-[10px] text-slate-500">Local team</span></span><Settings2 className="h-4 w-4 text-slate-500" /></button>
      </div>
    </aside>
  );
}
