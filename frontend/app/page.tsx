"use client";

import {
  AlertCircle,
  ArrowUp,
  Bot,
  Briefcase,
  CheckCircle2,
  Copy,
  Brain,
  Globe2,
  LoaderCircle,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { AgentRegistryView } from "@/components/AgentRegistryView";
import { ApprovalWorkspace } from "@/components/ApprovalWorkspace";
import { ChatMarkdown } from "@/components/ChatMarkdown";
import { DashboardView } from "@/components/DashboardView";
import { ExecutionView } from "@/components/ExecutionView";
import { HistoryView } from "@/components/HistoryView";
import { IntegrationCenterView } from "@/components/IntegrationCenterView";
import { IntelligenceCenterView } from "@/components/IntelligenceCenterView";
import { MemoryView } from "@/components/MemoryView";
import { OperationsCenterView } from "@/components/OperationsCenterView";
import { RoomDrawer } from "@/components/RoomDrawer";
import { HeaderLinks, Sidebar, WorkspaceNav } from "@/components/Sidebar";
import { WorkflowGraph } from "@/components/WorkflowGraph";
import { WorkspaceView } from "@/components/WorkspaceView";
import { ApiRequestError, chiefOfStaffApi, API_BASE_URL } from "@/services/api";
import { useChiefOfStaff } from "@/hooks/useChiefOfStaff";
import type { NavSection, WorkspaceRoom } from "@/types/planning";

const SECTION_TITLES: Record<NavSection, string> = {
  dashboard: "Workspace overview", workspace: "Plan a task", workflow: "Workflow graph",
  approval: "Review & approvals", execution: "Execution center", memory: "Memory & knowledge",
  integrations: "Integrations", intelligence: "AI intelligence", operations: "Operations",
  agents: "Workforce agents", history: "Plan history",
};

export default function HomePage() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [mobileProfileOpen, setMobileProfileOpen] = useState(false);
  const [mode, setMode] = useState<"hub" | "agent">("hub");
  const [section, setSection] = useState<NavSection>("workspace");
  const [presetInstruction, setPresetInstruction] = useState<string | undefined>();
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [chatLog, setChatLog] = useState<Array<{ role: "user" | "agent"; text: string; provider?: string; model?: string; isError?: boolean; errorCategory?: string; retryable?: boolean; createdAt?: string }>>([]);
  const [chatPending, setChatPending] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversationList, setConversationList] = useState<Array<{ conversation_id: string; title: string; updated_at: string }>>([]);
  const [chatNotice, setChatNotice] = useState<string | null>(null);
  const [agentPanelTab, setAgentPanelTab] = useState<"details" | "memory" | "browser">("details");
  const [agentMemory, setAgentMemory] = useState<Array<{ title: string; content: string; category: string; score: number }>>([]);
  const [memoryLoading, setMemoryLoading] = useState(false);
  const [memoryError, setMemoryError] = useState<string | null>(null);
  const [globalSearch, setGlobalSearch] = useState("");
  const [rooms, setRooms] = useState<WorkspaceRoom[]>([]);
  const [selectedRoomId, setSelectedRoomId] = useState<string | null>(null);
  const [roomDrawerOpen, setRoomDrawerOpen] = useState(false);
  const searchInput = useRef<HTMLInputElement>(null);
  const chatRequestId = useRef(0);

  useEffect(() => {
    if (!mobileSidebarOpen && !mobileProfileOpen) return;
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") { setMobileSidebarOpen(false); setMobileProfileOpen(false); }
    }
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [mobileSidebarOpen, mobileProfileOpen]);

  useEffect(() => { setMobileProfileOpen(false); }, [mode, selectedAgentId]);

  const {
    health,
    datasets,
    agents,
    plans,
    activePlan,
    loading,
    initializing,
    error,
    notice,
    setError,
    setNotice,
    refreshAll,
    generatePlan,
    selectPlan,
    savePlanEdits,
    regeneratePlan,
    approvePlan,
    rejectPlan,
    toggleAgentAvailability,
    registerNewAgent,
  } = useChiefOfStaff();

  const selectedAgent = agents.find((a) => a.agent_id === selectedAgentId) || null;
  const profileAgent = selectedAgent || agents[0] || null;
  const selectedRoom = rooms.find((room) => room.room_id === selectedRoomId) || null;

  useEffect(() => {
    fetch(`${API_BASE_URL}/api/v1/workspaces/rooms`, { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error("Could not load workspaces.");
        const data = await response.json() as WorkspaceRoom[];
        setRooms(data);
        setSelectedRoomId((current) => current || data[0]?.room_id || null);
      })
      .catch(() => setRooms([]));
  }, []);

  useEffect(() => {
    function focusSearch(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchInput.current?.focus();
      }
    }
    window.addEventListener("keydown", focusSearch);
    return () => window.removeEventListener("keydown", focusSearch);
  }, []);

  const searchResults = globalSearch.trim()
    ? [
        ...Object.entries(SECTION_TITLES)
          .filter(([, title]) => title.toLowerCase().includes(globalSearch.toLowerCase()))
          .map(([id, title]) => ({ label: title, kind: "Workspace section", run: () => { setSection(id as NavSection); setMode("hub"); } })),
        ...agents
          .filter((agent) => agent.agent_name.toLowerCase().includes(globalSearch.toLowerCase()))
          .map((agent) => ({ label: agent.agent_name, kind: "AI specialist", run: () => { void handleSelectAgent(agent.agent_id); } })),
      ].slice(0, 8)
    : [];

  function loadMeetUniversityDemo() {
    setPresetInstruction("Research the overseas education market for MeetUniversity, identify five competitors, compare their positioning using verifiable sources, and prepare a concise market intelligence brief.");
    setSection("workspace");
    setMode("hub");
  }

  async function handleSelectAgent(agentId: string) {
    chatRequestId.current += 1;
    setSelectedAgentId(agentId);
    setMode("agent");
    setChatLog([]);
    setConversationId(null);
    setChatPending(false);
    setChatNotice(null);
    setAgentPanelTab("details");
    setAgentMemory([]);
    setMemoryError(null);
    try {
      const conversations = await chiefOfStaffApi.listChatConversations(agentId);
      setConversationList(conversations);
      if (conversations[0]) await handleLoadConversation(conversations[0].conversation_id, agentId);
    } catch {
      setConversationList([]);
    }
  }

  async function handleLoadConversation(id: string, agentId = selectedAgentId) {
    if (!agentId) return;
    const requestId = ++chatRequestId.current;
    setConversationId(id);
    setChatLog([]);
    setChatPending(false);
    try {
      const messages = await chiefOfStaffApi.getChatMessages(id);
      if (chatRequestId.current !== requestId) return;
      setChatLog(messages.map((message) => ({
        role: message.role === "user" ? "user" : "agent",
        text: message.content,
        provider: message.provider || undefined,
        model: message.model || undefined,
        createdAt: message.created_at,
      })));
    } catch (err) {
      if (chatRequestId.current === requestId) setChatNotice(err instanceof Error ? err.message : "Could not load conversation history.");
    }
  }

  function handleNewChat() {
    chatRequestId.current += 1;
    setConversationId(null);
    setChatLog([]);
    setChatInput("");
    setChatPending(false);
    setChatNotice(null);
  }

  async function handleAgentPanelTab(tab: "details" | "memory" | "browser") {
    setAgentPanelTab(tab);
    if (tab !== "memory" || !selectedAgent) return;
    setMemoryLoading(true);
    setMemoryError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/memory/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: selectedAgent.agent_name, caller_agent_id: selectedAgent.agent_id, limit: 5 }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body?.detail || `Memory search failed (${response.status}).`);
      setAgentMemory(body.map((hit: { memory: { title: string; content: string; category: string }; score: number }) => ({
        title: hit.memory.title,
        content: hit.memory.content,
        category: hit.memory.category,
        score: hit.score,
      })));
    } catch (err) {
      setMemoryError(err instanceof Error ? err.message : "Could not load agent memory.");
      setAgentMemory([]);
    } finally {
      setMemoryLoading(false);
    }
  }

  async function handleOpenPlan(planId: string) {
    const loaded = await selectPlan(planId);
    if (loaded) {
      setMode("hub");
      setSection("workspace");
    }
  }

  async function handleAgentChat(promptText?: string) {
    const text = (promptText ?? chatInput).trim();
    if (!text || !selectedAgent || chatPending) return;
    const conversation = [...chatLog, { role: "user" as const, text, createdAt: new Date().toISOString() }];
    const requestId = ++chatRequestId.current;
    setChatLog(conversation);
    if (!promptText) setChatInput("");
    setChatPending(true);
    try {
      const response = await chiefOfStaffApi.chatWithAgent(
        selectedAgent.agent_id,
        [{ role: "user", content: text }],
        conversationId,
      );
      if (chatRequestId.current === requestId) {
        setConversationId(response.conversation_id);
        setChatLog((prev) => [...prev, { role: "agent", text: response.content, provider: response.provider, model: response.model, createdAt: new Date().toISOString() }]);
        chiefOfStaffApi.listChatConversations(selectedAgent.agent_id).then(setConversationList).catch(() => undefined);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : "The AI response could not be loaded.";
      if (chatRequestId.current === requestId) setChatLog((prev) => [...prev, {
        role: "agent",
        text: message,
        isError: true,
        errorCategory: err instanceof ApiRequestError ? err.category : undefined,
        retryable: err instanceof ApiRequestError ? err.retryable : undefined,
        createdAt: new Date().toISOString(),
      }]);
    } finally {
      if (chatRequestId.current === requestId) setChatPending(false);
    }
  }

  async function handleCreateRoom(input: { name: string; topic: string; member_agent_ids: string[] }) {
    const response = await fetch(`${API_BASE_URL}/api/v1/workspaces/rooms`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body?.detail?.message || body?.detail || `Room creation failed (${response.status}).`);
    const created = body as WorkspaceRoom;
    setRooms((current) => [...current, created]);
    setSelectedRoomId(created.room_id);
    setSection("workspace");
    setMode("hub");
    setRoomDrawerOpen(false);
  }

  return (
    <div className="app-shell flex min-h-screen flex-col bg-[linear-gradient(135deg,#f2f6ff_0%,#fafbff_48%,#f3f7ff_100%)] lg:flex-row">
      {mobileSidebarOpen && <button type="button" aria-label="Close sidebar" onClick={() => setMobileSidebarOpen(false)} className="mobile-sidebar-backdrop" />}
      <div className={`sidebar-shell ${sidebarOpen ? "sidebar-desktop-open" : ""} ${mobileSidebarOpen ? "sidebar-mobile-open" : ""}`} onClickCapture={(event) => { if ((event.target as HTMLElement).closest("button")) setMobileSidebarOpen(false); }}>
      <button type="button" aria-label="Close sidebar" onClick={() => setMobileSidebarOpen(false)} className="mobile-sidebar-close"><X className="h-5 w-5" /></button>
      <Sidebar
        mode={mode}
        section={section}
        selectedAgentId={selectedAgentId}
        agents={agents}
        rooms={rooms}
        selectedRoomId={selectedRoomId}
        health={health}
        onSelectHub={() => setMode("hub")}
        onSelectAgent={(id) => { void handleSelectAgent(id); }}
        onNewChat={() => { const id = selectedAgentId || agents[0]?.agent_id; if (id) void (async () => { await handleSelectAgent(id); handleNewChat(); })(); }}
        onSelectSection={(next) => { setSection(next); setMode("hub"); }}
        onSelectRoom={(roomId) => { setSelectedRoomId(roomId); setSection("workspace"); setMode("hub"); }}
        onCreateRoom={() => setRoomDrawerOpen(true)}
      />
      </div>

      <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden lg:h-screen">
        <header className="workspace-header relative z-30 px-4 pb-2 pt-4 sm:px-6 lg:px-8">
          <div className="header-search flex min-w-0 items-center gap-3">
            <button type="button" onClick={() => { if (window.matchMedia("(min-width: 1024px)").matches) setSidebarOpen((open) => !open); else setMobileSidebarOpen(true); }} aria-label="Toggle sidebar" title="Toggle sidebar" className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white bg-white/80 text-slate-600 shadow-sm transition hover:bg-blue-50 hover:text-blue-700">
              {sidebarOpen ? <PanelLeftClose className="h-4 w-4" /> : <PanelLeftOpen className="h-4 w-4" />}
            </button>
            <div className="relative min-w-0 flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-blue-500" />
            <input ref={searchInput} value={globalSearch} onChange={(event) => setGlobalSearch(event.target.value)} onKeyDown={(event) => { if (event.key === "Escape") setGlobalSearch(""); if (event.key === "Enter" && searchResults[0]) { searchResults[0].run(); setGlobalSearch(""); } }} placeholder="Search anything… (Ctrl + K)" className="w-full rounded-full border border-white bg-white/75 py-2.5 pl-10 pr-4 text-sm text-slate-800 shadow-[0_6px_20px_rgba(37,79,171,0.08)] outline-none backdrop-blur focus:border-blue-300 focus:ring-4 focus:ring-blue-100/70 placeholder:text-slate-400" />
            {searchResults.length > 0 && <div className="absolute left-0 right-0 top-[calc(100%+8px)] overflow-hidden rounded-2xl border border-blue-100 bg-white p-1.5 shadow-xl">{searchResults.map((item) => <button key={`${item.kind}-${item.label}`} type="button" onClick={() => { item.run(); setGlobalSearch(""); }} className="flex w-full items-center justify-between rounded-xl px-3 py-2.5 text-left hover:bg-blue-50"><span className="text-sm font-medium text-slate-800">{item.label}</span><span className="text-[10px] uppercase tracking-wide text-slate-400">{item.kind}</span></button>)}</div>}
            </div>
          </div>
          <HeaderLinks mode={mode} section={section} onSelectSection={(next) => { setSection(next); setMode("hub"); }} />
          <div className="header-status flex items-center gap-2 sm:gap-3">
            <div className={`inline-flex items-center gap-2 rounded-full border px-3 py-2 text-xs font-semibold shadow-sm ${health?.status === "ok" ? "border-emerald-100 bg-emerald-50/90 text-emerald-700" : "border-rose-100 bg-rose-50 text-rose-700"}`} title={health?.status === "ok" ? "System Online" : "System Unavailable"}><span className={`h-2 w-2 rounded-full ${health?.status === "ok" ? "bg-emerald-500" : "bg-rose-500"}`} /><span className="status-label">{health?.status === "ok" ? "System Online" : "System Unavailable"}</span></div>
            <button type="button" onClick={() => { setSection("intelligence"); setMode("hub"); }} title="Configure AI provider" className="flex h-9 w-9 items-center justify-center rounded-full border border-white bg-white/80 text-slate-600 shadow-sm transition hover:text-blue-700"><Sparkles className="h-4 w-4" /></button>
          </div>
        </header>
        <WorkspaceNav mode={mode} section={section} onSelectSection={(next) => { setSection(next); setMode("hub"); }} onSelectChat={() => { const id = selectedAgentId || agents[0]?.agent_id; if (id) void handleSelectAgent(id); }} />
        {mode === "hub" ? (
          <div className="flex min-h-0 flex-1 flex-col overflow-y-auto">
            <header className="relative z-10 mx-3 mt-3 rounded-2xl border border-white/80 bg-white/70 px-4 py-3 shadow-sm backdrop-blur-xl sm:mx-5 sm:px-7">
              <div className="flex min-h-10 flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-700">
                    <Briefcase className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <h1 className="text-sm font-bold tracking-tight text-slate-950">Workforce Operations</h1>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${health?.llm_available ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-800"}`}>{health?.llm_available ? "Provider configured" : "Provider setup needed"}</span>
                    </div>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      {agents.length} agents <span className="px-1 text-slate-300">·</span> {rooms.length} rooms <span className="px-1 text-slate-300">·</span> {new Set(agents.flatMap((agent) => agent.capabilities)).size} skills{selectedRoom ? <><span className="px-1 text-slate-300">·</span>Room: {selectedRoom.name}</> : null}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button type="button" onClick={loadMeetUniversityDemo} className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-blue-700"><Sparkles className="h-3.5 w-3.5" /> Load MeetUniversity demo</button>
                  <button type="button" onClick={refreshAll} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:border-slate-300 hover:bg-slate-50"><RefreshCw className="h-3.5 w-3.5" /> Refresh</button>
                </div>
              </div>
            </header>

            <div className="mx-auto grid w-full max-w-[1700px] grid-cols-1 gap-5 p-3 sm:p-5 lg:p-7 2xl:grid-cols-[minmax(0,1fr)_310px]">
            <div className="min-w-0 space-y-5">
              <section className="relative isolate overflow-hidden rounded-3xl border border-white/80 bg-[linear-gradient(110deg,#e3eaff_0%,#edf1ff_50%,#b7d2ff_100%)] px-6 py-6 shadow-[0_14px_36px_rgba(52,92,184,0.12)] sm:px-8 sm:py-7">
                <div className="absolute -right-10 -top-20 -z-10 h-64 w-64 rounded-full bg-white/45 blur-3xl" />
                <div className="flex flex-wrap items-center justify-between gap-5">
                  <div><div className="text-[10px] font-bold uppercase tracking-[0.2em] text-blue-700">OpenCrewBot · AI Workforce</div><h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-950 sm:text-3xl">Welcome back to your workspace</h2><p className="mt-2 max-w-xl text-sm text-slate-700">Your AI workforce is ready to plan, execute, and improve work with clear human review.</p></div>
                  <button type="button" onClick={() => { if (profileAgent) void handleSelectAgent(profileAgent.agent_id); else setSection("workspace"); }} className="inline-flex items-center gap-2 rounded-2xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-700/20 transition hover:-translate-y-0.5"><Sparkles className="h-4 w-4" />{profileAgent ? `Chat with ${profileAgent.agent_name}` : "Build · Execute · Improve"}</button>
                </div>
              </section>
              {error && (
                <div className="flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                  <div className="flex items-start gap-2.5">
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{error}</span>
                  </div>
                  <button type="button" onClick={() => setError(null)}><X className="h-4 w-4" /></button>
                </div>
              )}
              {notice && (
                <div className="flex items-start justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
                  <div className="flex items-start gap-2.5">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{notice}</span>
                  </div>
                  <button type="button" onClick={() => setNotice(null)}><X className="h-4 w-4" /></button>
                </div>
              )}

              {initializing ? (
                <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
                  Loading OpenCrewBot 2.0…
                </div>
              ) : (
                <>
                  {section === "dashboard" && (
                    <DashboardView
                      health={health}
                      datasets={datasets}
                      agents={agents}
                      plans={plans}
                      onNavigate={setSection}
                      onOpenPlan={handleOpenPlan}
                    />
                  )}
                  {section === "workspace" && (
                    <WorkspaceView
                      activePlan={activePlan}
                      loading={loading}
                      onGenerate={generatePlan}
                      onNavigate={setSection}
                      presetInstruction={presetInstruction}
                      roomContext={selectedRoom ? { name: selectedRoom.name, topic: selectedRoom.topic } : null}
                    />
                  )}
                  {section === "workflow" && (
                    <WorkflowGraph plan={activePlan} plans={plans} onSelectPlan={selectPlan} />
                  )}
                  {section === "approval" && (
                    <ApprovalWorkspace
                      plan={activePlan}
                      agents={agents}
                      loading={loading}
                      onSaveEdits={savePlanEdits}
                      onRegenerate={regeneratePlan}
                      onApprove={approvePlan}
                      onReject={rejectPlan}
                    />
                  )}
                  {section === "execution" && (
                    <ExecutionView plans={plans} onGoToApprovals={() => setSection("approval")} />
                  )}
                  {section === "memory" && <MemoryView />}
                  {section === "integrations" && <IntegrationCenterView />}
                  {section === "intelligence" && <IntelligenceCenterView />}
                  {section === "operations" && <OperationsCenterView />}
                  {section === "agents" && (
                    <AgentRegistryView
                      agents={agents}
                      onToggleAvailability={toggleAgentAvailability}
                      onRegisterAgent={registerNewAgent}
                    />
                  )}
                  {section === "history" && <HistoryView plans={plans} onOpenPlan={handleOpenPlan} />}
                </>
              )}
            </div>
            {profileAgent && <aside className="hidden space-y-3 2xl:block">
              <div className="sticky top-4 space-y-3">
                <section className="rounded-3xl border border-white bg-white/85 p-5 text-center shadow-[0_10px_30px_rgba(37,79,171,0.08)] backdrop-blur">
                  <div className="mx-auto flex h-20 w-20 items-center justify-center rounded-full bg-gradient-to-br from-blue-500 to-indigo-700 text-white shadow-lg shadow-blue-700/20"><Bot className="h-10 w-10" /></div>
                  <h2 className="mt-3 text-lg font-bold text-slate-950">{profileAgent.agent_name}</h2>
                  <p className="mt-0.5 text-xs capitalize text-slate-500">{profileAgent.supported_task_types[0]?.replace(/_/g, " ") || "AI Specialist"}</p>
                  <span className={`mt-3 inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-semibold ${profileAgent.availability === "active" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}><span className={`h-1.5 w-1.5 rounded-full ${profileAgent.availability === "active" ? "bg-emerald-500" : "bg-amber-500"}`} />{profileAgent.availability}</span>
                </section>
                <section className="rounded-2xl border border-white bg-white/85 p-4 shadow-sm"><div className="text-xs font-semibold text-blue-700">About</div><p className="mt-2 text-xs leading-5 text-slate-600">{profileAgent.description}</p></section>
                <section className="rounded-2xl border border-white bg-white/85 p-4 shadow-sm"><div className="flex items-center justify-between gap-2"><div><div className="text-xs font-semibold text-slate-900">Default model</div><div className="mt-1 text-xs text-slate-700">{health?.llm_available ? health.llm_model : "Provider setup required"}</div><div className="mt-0.5 text-[10px] text-slate-500">{health?.llm_available ? health.llm_provider_configured : "AI Intelligence"}</div></div><button type="button" onClick={() => setSection("intelligence")} className="rounded-full border border-blue-100 bg-blue-50 px-3 py-1.5 text-[11px] font-semibold text-blue-700 hover:bg-blue-100">Configure</button></div><p className="mt-2 text-[10px] leading-4 text-slate-400">Provider configuration does not confirm a live connection. Use the provider test to verify it.</p></section>
                <section className="rounded-2xl border border-white bg-white/85 p-4 shadow-sm"><div className="text-xs font-semibold text-slate-900">Capabilities</div><div className="mt-2 flex flex-wrap gap-1.5">{profileAgent.capabilities.slice(0, 8).map((capability) => <span key={capability} className="rounded-lg bg-blue-50 px-2 py-1 text-[10px] text-blue-800">{capability.replace(/_/g, " ")}</span>)}</div></section>
                <button type="button" onClick={() => void handleSelectAgent(profileAgent.agent_id)} className="w-full rounded-2xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-blue-700/15 transition hover:shadow-xl">Open {profileAgent.agent_name} chat</button>
              </div>
            </aside>}
            </div>
          </div>
        ) : (
          selectedAgent && (
            <div className="flex min-h-0 flex-1 flex-col bg-white/80">
              <div className="flex min-h-0 flex-1 flex-col xl:flex-row">
              <section className="flex min-h-0 min-w-0 flex-1 flex-col">
                <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5 sm:px-8">
                  <div className="flex items-center gap-3"><div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm shadow-blue-700/20"><Bot className="h-4 w-4" /></div><div><div className="text-sm font-bold text-slate-900">{selectedAgent.agent_name}</div><div className="text-[11px] text-slate-500">Specialist workspace <span className="px-1 text-slate-300">·</span> {health?.llm_available ? `${health.llm_provider_configured} configured` : "AI provider not configured"}</div></div></div>
                  <div className="flex min-w-0 flex-wrap items-center gap-2">
                    <button type="button" onClick={() => setMobileProfileOpen(true)} className="profile-toggle rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700">Profile</button>
                    <select aria-label="Conversation history" value={conversationId || ""} onChange={(event) => event.target.value ? void handleLoadConversation(event.target.value) : handleNewChat()} className="max-w-44 rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-600 outline-none focus:border-blue-400">
                      <option value="">New conversation</option>
                      {conversationList.map((item) => <option key={item.conversation_id} value={item.conversation_id}>{item.title}</option>)}
                    </select>
                    <button type="button" onClick={handleNewChat} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"><Plus className="h-3.5 w-3.5" /> New chat</button>
                  </div>
                </header>
                <div className="chat-scroll min-h-0 flex-1 overflow-y-auto px-3 py-5 sm:px-6 sm:py-6 xl:px-8">
                  <div className="mx-auto w-full max-w-3xl space-y-5">
                  {chatNotice && <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800">{chatNotice}<button type="button" onClick={() => setChatNotice(null)} className="ml-3 font-semibold underline">Dismiss</button></div>}
                  {chatLog.length === 0 ? (
                    <div className="flex min-h-[54vh] flex-col items-center justify-center px-4 text-center">
                      <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-indigo-700 text-white shadow-lg shadow-blue-800/15">
                        <Bot className="h-7 w-7" />
                      </div>
                      <div className="mt-5 text-[11px] font-bold uppercase tracking-[0.18em] text-blue-600">Your AI specialist</div>
                      <h2 className="mt-2 text-2xl font-bold tracking-tight text-slate-950">Work with {selectedAgent.agent_name}</h2>
                      <p className="mt-2 max-w-lg text-sm leading-6 text-slate-500">{selectedAgent.description}</p>
                      <div className={`mt-5 max-w-lg rounded-xl px-4 py-3 text-left text-xs leading-5 ${health?.llm_available ? "border border-emerald-200 bg-emerald-50 text-emerald-900" : "border border-amber-200 bg-amber-50 text-amber-900"}`}>
                        <div className="font-semibold">{health?.llm_available ? `Configured: ${health.llm_provider_configured} · ${health.llm_model}` : "Live chat needs an AI provider"}</div>
                        <div className="mt-1">A configured endpoint is not a live connection. Run the provider test before relying on chat responses.</div>
                        <button type="button" onClick={() => { setSection("intelligence"); setMode("hub"); }} className="mt-2 font-semibold underline underline-offset-2">Configure or test provider</button>
                      </div>
                      <div className="mt-7 flex max-w-2xl flex-wrap justify-center gap-2">
                        {[
                          `Help me scope a ${selectedAgent.supported_task_types[0]?.replace(/_/g, " ") || "specialist"} task`,
                          `What information do you need to produce ${selectedAgent.expected_output.toLowerCase()}?`,
                        ].map((suggestion, i) => (
                          <button
                            key={i}
                            type="button"
                            onClick={() => handleAgentChat(suggestion)}
                            className="rounded-full border border-slate-200 bg-white px-4 py-2.5 text-xs font-medium text-slate-700 shadow-sm transition hover:-translate-y-0.5 hover:border-blue-200 hover:bg-blue-50/50 hover:text-blue-800"
                          >
                            {suggestion}
                          </button>
                        ))}
                      </div>
                    </div>
                  ) : (
                    chatLog.map((msg, i) => <div key={`${i}-${msg.createdAt || "message"}`} className={`flex gap-3 ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
                      {msg.role === "agent" && <span className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white"><Bot className="h-4 w-4" /></span>}
                      <div className={`group min-w-0 max-w-[min(88%,760px)] rounded-2xl px-4 py-3.5 text-sm leading-6 shadow-sm ${msg.role === "user" ? "rounded-br-md bg-slate-950 text-white" : msg.isError ? "rounded-bl-md border border-rose-200 bg-rose-50 text-rose-800" : "rounded-bl-md border border-slate-200 bg-white text-slate-800"}`}>
                        {msg.role === "agent" && !msg.isError ? <ChatMarkdown text={msg.text} /> : <div className="whitespace-pre-wrap">{msg.text}</div>}
                        <div className={`mt-2 flex items-center justify-between gap-5 text-[10px] ${msg.role === "user" ? "text-slate-300" : "text-slate-400"}`}>
                          <span>{msg.provider && msg.model ? `${msg.provider} · ${msg.model}` : msg.createdAt ? new Date(msg.createdAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""}</span>
                          {msg.role === "agent" && !msg.isError && <button type="button" aria-label="Copy response" onClick={() => { void navigator.clipboard.writeText(msg.text).then(() => setChatNotice("Response copied to clipboard.")).catch(() => setChatNotice("Clipboard access is unavailable in this browser.")); }} className="inline-flex items-center gap-1 opacity-0 transition hover:text-blue-600 focus:opacity-100 group-hover:opacity-100"><Copy className="h-3 w-3" /> Copy</button>}
                          {msg.role === "agent" && msg.isError && (msg.retryable === false ? <button type="button" onClick={() => { setSection("intelligence"); setMode("hub"); }} className="inline-flex items-center gap-1 font-semibold hover:text-rose-950">Configure provider</button> : <button type="button" onClick={() => { const lastPrompt = [...chatLog.slice(0, i)].reverse().find((entry) => entry.role === "user")?.text; if (lastPrompt) void handleAgentChat(lastPrompt); }} className="inline-flex items-center gap-1 font-semibold hover:text-rose-950"><RefreshCw className="h-3 w-3" /> Retry</button>)}
                        </div>
                      </div>
                    </div>)
                  )}
                  {chatPending && <div className="flex items-center gap-3 text-xs text-slate-500"><span className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-600 text-white"><Bot className="h-4 w-4" /></span><span className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2"><LoaderCircle className="h-3.5 w-3.5 animate-spin text-blue-600" /> {selectedAgent.agent_name} is preparing a response…</span></div>}
                  </div>
                </div>

                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleAgentChat();
                  }}
                  className="sticky bottom-0 mx-auto mb-4 flex w-[calc(100%-2rem)] max-w-3xl items-end gap-3 rounded-2xl border border-slate-200 bg-white p-2.5 shadow-lg shadow-slate-900/5 ring-1 ring-slate-900/[0.02] sm:mb-6 sm:w-[calc(100%-4rem)]"
                >
                  <textarea
                    rows={Math.min(4, Math.max(1, chatInput.split("\n").length))}
                    value={chatInput}
                    onChange={(e) => setChatInput(e.target.value)}
                    placeholder={`Message ${selectedAgent.agent_name}...`}
                    onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); if (!chatPending && chatInput.trim()) void handleAgentChat(); } }}
                    className="max-h-32 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 text-sm leading-5 text-slate-900 outline-none placeholder:text-slate-400"
                  />
                  <button
                    type="submit"
                    disabled={chatPending || !chatInput.trim()}
                    aria-label="Send message"
                    className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {chatPending ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <ArrowUp className="h-4 w-4" />}
                  </button>
                </form>
                <div className="-mt-3 mb-3 text-center text-[10px] text-slate-400">Enter to send · Shift + Enter for a new line</div>
              </section>

              {mobileProfileOpen && <button type="button" aria-label="Close profile" onClick={() => setMobileProfileOpen(false)} className="profile-backdrop" />}
              <aside className={`agent-profile-panel w-full shrink-0 border-t border-slate-200 bg-slate-50 p-4 sm:p-5 xl:w-[340px] xl:border-l xl:border-t-0 ${mobileProfileOpen ? "profile-open" : ""}`}>
                <button type="button" aria-label="Close profile" onClick={() => setMobileProfileOpen(false)} className="profile-close"><X className="h-5 w-5" /></button>
                <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl bg-blue-600 text-white shadow-lg shadow-blue-700/15"><Bot className="h-8 w-8" /></div>
                <div className="mt-3 text-center"><h2 className="text-lg font-bold tracking-tight text-slate-950">{selectedAgent.agent_name}</h2><p className="mt-0.5 text-xs text-slate-500">{selectedAgent.supported_task_types[0]?.replace(/_/g, " ") || "AI specialist"} · @{selectedAgent.agent_id}</p></div>

                <div className="mt-5 grid grid-cols-3 rounded-xl bg-slate-200/70 p-1" role="tablist" aria-label="Agent profile sections">
                  {(["details", "memory", "browser"] as const).map((tab) => <button key={tab} type="button" role="tab" aria-selected={agentPanelTab === tab} onClick={() => { void handleAgentPanelTab(tab); }} className={`rounded-lg px-2 py-2 text-xs font-semibold capitalize transition ${agentPanelTab === tab ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800"}`}>{tab}</button>)}
                </div>

                <div className="mt-4 space-y-3 text-xs">
                  {agentPanelTab === "details" && <>
                    <section className="rounded-2xl border border-slate-200 bg-white p-4"><div className="font-semibold text-slate-900">About</div><p className="mt-2 leading-5 text-slate-600">{selectedAgent.description}</p></section>
                    <section className="rounded-2xl border border-slate-200 bg-white p-4"><div className="font-semibold text-slate-900">Default model</div><div className="mt-3 flex items-center justify-between gap-2"><div><div className="font-semibold text-slate-900">{health?.llm_available ? health.llm_model : "No model configured"}</div><div className="mt-1 text-[11px] text-slate-500">{health?.llm_available ? `${health.llm_provider_configured} · provider config` : "Set up an AI provider to chat"}</div></div><button type="button" onClick={() => { setSection("intelligence"); setMode("hub"); }} className="rounded-full bg-slate-100 px-3 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-blue-50 hover:text-blue-700">Configure</button></div><p className="mt-2 text-[10px] leading-4 text-slate-400">A configured endpoint is not a verified connection. Run the live test in AI intelligence.</p></section>
                    <section className="rounded-2xl border border-slate-200 bg-white p-4"><div className="font-semibold text-slate-900">Capabilities</div><div className="mt-2 flex flex-wrap gap-1.5">{selectedAgent.capabilities.map((cap) => <span key={cap} className="rounded-md bg-slate-100 px-2 py-1 font-mono text-[10px] text-slate-700">{cap.replace(/_/g, " ")}</span>)}</div><div className="mt-3 border-t border-slate-100 pt-3"><div className="font-semibold text-slate-900">Tool permissions</div><div className="mt-2 flex flex-wrap gap-1.5">{selectedAgent.permissions.map((permission) => <span key={permission} className="rounded-full bg-blue-50 px-2 py-1 text-[10px] font-medium text-blue-700">{permission.replace(/_/g, " ")}</span>)}</div></div></section>
                    <section className="rounded-2xl border border-slate-200 bg-white p-4"><div className="font-semibold text-slate-900">Availability</div><div className={`mt-2 inline-flex items-center gap-2 font-semibold uppercase ${selectedAgent.availability === "active" ? "text-emerald-700" : "text-amber-700"}`}><span className={`h-2 w-2 rounded-full ${selectedAgent.availability === "active" ? "bg-emerald-500" : "bg-amber-500"}`} />{selectedAgent.availability}</div></section>
                    <button type="button" onClick={() => { setSection("integrations"); setMode("hub"); }} className="w-full rounded-xl border border-slate-200 bg-white p-3 text-left text-xs font-semibold text-slate-700 hover:border-blue-200 hover:text-blue-700">Connections <span className="mt-1 block font-normal text-slate-500">Manage connected services and action permissions →</span></button>
                  </>}

                  {agentPanelTab === "memory" && <section className="rounded-2xl border border-slate-200 bg-white p-4"><div className="flex items-center gap-2 font-semibold text-slate-900"><Brain className="h-4 w-4 text-blue-600" /> Agent memory</div><p className="mt-1 text-[11px] text-slate-500">Search the memory store using this agent’s visibility scope.</p>{memoryLoading ? <div className="mt-4 text-slate-500">Searching memory…</div> : memoryError ? <div className="mt-4 rounded-lg bg-rose-50 p-3 text-rose-700">{memoryError}</div> : agentMemory.length ? <div className="mt-3 space-y-2">{agentMemory.map((item, i) => <article key={`${item.title}-${i}`} className="rounded-xl bg-slate-50 p-3"><div className="font-semibold text-slate-800">{item.title}</div><div className="mt-1 line-clamp-4 text-[11px] leading-4 text-slate-600">{item.content}</div><div className="mt-2 text-[10px] text-slate-400">{item.category} · relevance {Math.round(item.score * 100)}%</div></article>)}</div> : <div className="mt-4 rounded-xl border border-dashed border-slate-200 p-4 text-center text-slate-500">No matching memory records were returned.</div>}<button type="button" onClick={() => { setSection("memory"); setMode("hub"); }} className="mt-3 inline-flex items-center gap-1 font-semibold text-blue-700 hover:text-blue-900">Open Memory Center <ArrowUp className="h-3 w-3 rotate-45" /></button></section>}

                  {agentPanelTab === "browser" && <section className="rounded-2xl border border-slate-200 bg-white p-4"><div className="flex items-center gap-2 font-semibold text-slate-900"><Globe2 className="h-4 w-4 text-blue-600" /> Browser & web search</div><div className="mt-3 rounded-xl bg-amber-50 p-3"><div className="font-semibold text-amber-900">Live search is not configured</div><p className="mt-1 leading-5 text-amber-800">This chat does not browse the web. It will not present current claims or source links as verified.</p></div><p className="mt-3 leading-5 text-slate-500">The execution engine has a search tool boundary, but it currently returns no live sources until a search provider is added.</p><button type="button" onClick={() => { setSection("integrations"); setMode("hub"); }} className="mt-3 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50">Review integrations</button></section>}
                </div>
              </aside>
            </div>
            </div>
          )
        )}
      </main>
      <RoomDrawer open={roomDrawerOpen} agents={agents} onClose={() => setRoomDrawerOpen(false)} onCreate={handleCreateRoom} />
    </div>
  );
}
