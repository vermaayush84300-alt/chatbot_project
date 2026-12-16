"use client";

import { useCallback, useEffect, useState } from "react";
import { Brain, CheckCircle2, Network, Plus, RefreshCw, Search, ShieldAlert } from "lucide-react";
import { API_BASE_URL } from "@/services/api";

interface MemoryItem {
  memory_id: string;
  title: string;
  content: string;
  memory_type: string;
  category: string;
  visibility_scope: string;
  verification_status: string;
  version: number;
  created_at: string;
}

interface Analytics {
  total_memories: number;
  verified_memories: number;
  pending_reviews: number;
  open_conflicts: number;
  knowledge_entities: number;
  knowledge_relationships: number;
}

export function MemoryView() {
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [query, setQuery] = useState("");
  const [newTitle, setNewTitle] = useState("");
  const [newContent, setNewContent] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [aRes, mRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/v1/memory/analytics`, { cache: "no-store" }),
        fetch(`${API_BASE_URL}/api/v1/memory`, { cache: "no-store" }),
      ]);
      if (aRes.ok) setAnalytics(await aRes.json());
      if (mRes.ok) setMemories(await mRes.json());
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load memory center.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) {
      loadAll();
      return;
    }
    const res = await fetch(`${API_BASE_URL}/api/v1/memory/search`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, mode: "hybrid", limit: 20 }),
    });
    if (res.ok) {
      const ranked = await res.json();
      setMemories(ranked.map((r: { memory: MemoryItem }) => r.memory));
    }
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!newTitle.trim() || !newContent.trim()) return;
    const res = await fetch(`${API_BASE_URL}/api/v1/memory`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: newTitle,
        content: newContent,
        memory_type: "semantic",
        category: "organizational_knowledge",
        visibility_scope: "ORGANIZATION",
      }),
    });
    if (res.ok) {
      setNewTitle("");
      setNewContent("");
      loadAll();
    }
  }

  async function handleConsolidate() {
    await fetch(`${API_BASE_URL}/api/v1/memory/consolidate`, { method: "POST" });
    loadAll();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <Brain className="h-5 w-5 text-indigo-600" /> Module 3 · Organizational Memory & Knowledge Center
          </h1>
          <p className="text-sm text-slate-600">
            Persistent semantic, episodic, and procedural memory with hybrid retrieval, governance, and knowledge graph.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={handleConsolidate}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Network className="h-3.5 w-3.5" /> Consolidate & Reindex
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
          <div className="text-xs font-semibold uppercase text-slate-500">Total Memories</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.total_memories ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase text-slate-500">
            <span>Verified</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.verified_memories ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold uppercase text-slate-500">
            <span>Open Conflicts</span>
            <ShieldAlert className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.open_conflicts ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-500">Knowledge Entities</div>
          <div className="mt-2 text-2xl font-bold text-slate-900">{analytics?.knowledge_entities ?? 0}</div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <form onSubmit={handleCreate} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <Plus className="h-4 w-4 text-indigo-600" /> Add Verified Memory
          </h2>
          <div className="mt-3 space-y-3">
            <input
              type="text"
              required
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Memory title..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <textarea
              rows={3}
              required
              value={newContent}
              onChange={(e) => setNewContent(e.target.value)}
              placeholder="Verified knowledge content..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="w-full rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Save Memory
            </button>
          </div>
        </form>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <form onSubmit={handleSearch} className="mb-4 flex gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Hybrid keyword + semantic search..."
              className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
            >
              <Search className="h-3.5 w-3.5" /> Search
            </button>
          </form>

          {memories.length === 0 ? (
            <p className="text-sm text-slate-500">No memory records found.</p>
          ) : (
            <div className="max-h-96 space-y-3 overflow-y-auto">
              {memories.map((m) => (
                <div key={m.memory_id} className="rounded-xl border border-slate-200 p-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold text-slate-900">{m.title}</span>
                    <div className="flex gap-1.5 text-[11px] font-semibold">
                      <span className="rounded bg-indigo-50 px-2 py-0.5 text-indigo-700">{m.memory_type}</span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">{m.visibility_scope}</span>
                      <span className="rounded bg-emerald-50 px-2 py-0.5 text-emerald-700">v{m.version}</span>
                    </div>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-600">{m.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
