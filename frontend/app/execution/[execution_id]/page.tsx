"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, Download, Pause, Play, RefreshCw, XCircle } from "lucide-react";
import { executionService } from "@/services/executionService";
import type {
  AgentMessageRecord,
  ExecutionEventRecord,
  ExecutionReport,
  ExecutionSession,
  ExecutionTask,
  TaskArtifactRecord,
  ToolCallRecord,
} from "@/types/execution";

export default function ExecutionDetailPage() {
  const params = useParams<{ execution_id: string }>();
  const executionId = params.execution_id;

  const [session, setSession] = useState<ExecutionSession | null>(null);
  const [tasks, setTasks] = useState<ExecutionTask[]>([]);
  const [toolCalls, setToolCalls] = useState<ToolCallRecord[]>([]);
  const [messages, setMessages] = useState<AgentMessageRecord[]>([]);
  const [events, setEvents] = useState<ExecutionEventRecord[]>([]);
  const [artifacts, setArtifacts] = useState<TaskArtifactRecord[]>([]);
  const [report, setReport] = useState<ExecutionReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [s, t, tc, m, ev, art] = await Promise.all([
        executionService.getExecution(executionId),
        executionService.getTasks(executionId),
        executionService.getToolCalls(executionId),
        executionService.getMessages(executionId),
        executionService.getEvents(executionId),
        executionService.getArtifacts(executionId),
      ]);
      setSession(s);
      setTasks(t);
      setToolCalls(tc);
      setMessages(m);
      setEvents(ev);
      setArtifacts(art);
      if (["COMPLETED", "PARTIALLY_COMPLETED", "FAILED"].includes(s.status)) {
        const rep = await executionService.getReport(executionId);
        setReport(rep);
      }
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load execution details.");
    }
  }, [executionId]);

  useEffect(() => {
    loadData();
    const timer = setInterval(() => {
      loadData();
    }, 2000);
    return () => clearInterval(timer);
  }, [loadData]);

  return (
    <div className="standalone-page min-h-screen bg-slate-50 px-4 py-8 sm:px-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <Link href="/execution" className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600">
              <ArrowLeft className="h-3.5 w-3.5" /> Back to Execution Dashboard
            </Link>
            <h1 className="mt-2 text-xl font-bold text-slate-900">
              Execution Console · <span className="font-mono">{executionId}</span>
            </h1>
            {session && <p className="mt-1 text-sm text-slate-600">{session.original_objective}</p>}
          </div>

          {session && (
            <div className="flex flex-wrap gap-2">
              {session.status === "READY" && (
                <button
                  type="button"
                  onClick={() => executionService.start(executionId).then(loadData)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
                >
                  <Play className="h-3.5 w-3.5" /> Start
                </button>
              )}
              {session.status === "RUNNING" && (
                <button
                  type="button"
                  onClick={() => executionService.pause(executionId).then(loadData)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white"
                >
                  <Pause className="h-3.5 w-3.5" /> Pause
                </button>
              )}
              {session.status === "PAUSED" && (
                <button
                  type="button"
                  onClick={() => executionService.resume(executionId).then(loadData)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white"
                >
                  <Play className="h-3.5 w-3.5" /> Resume
                </button>
              )}
              {["READY", "RUNNING", "PAUSED", "WAITING_FOR_APPROVAL"].includes(session.status) && (
                <button
                  type="button"
                  onClick={() => executionService.cancel(executionId).then(loadData)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white"
                >
                  <XCircle className="h-3.5 w-3.5" /> Cancel
                </button>
              )}
            </div>
          )}
        </div>

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</div>
        )}

        {session && (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <span className="rounded-full bg-indigo-50 px-3 py-1 text-xs font-bold text-indigo-700">
                  {session.status}
                </span>
                <span className="text-xs text-slate-600">
                  {session.completed_tasks} / {session.total_tasks} tasks completed ({session.progress_percent}%)
                </span>
              </div>
              <button type="button" onClick={loadData} className="inline-flex items-center gap-1 text-xs text-slate-600 hover:text-slate-900">
                <RefreshCw className="h-3.5 w-3.5" /> Refresh
              </button>
            </div>
            <div className="mt-3 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full bg-indigo-600 transition-all"
                style={{ width: `${session.progress_percent}%` }}
              />
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="mb-4 text-base font-semibold text-slate-900">Task Board</h2>
          <div className="grid gap-4 md:grid-cols-2">
            {tasks.map((t) => (
              <div key={t.task_execution_id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs font-bold text-white">
                    {t.plan_task_id}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                    {t.state}
                  </span>
                </div>
                <p className="mt-2 text-sm font-semibold text-slate-900">{t.description}</p>
                <div className="mt-1 text-xs text-slate-500">
                  Agent: {t.agent_name || "Unassigned"} · Attempts: {t.attempt_count}
                  {t.duration_ms !== null ? ` · ${t.duration_ms}ms` : ""}
                </div>
                {t.output_summary && (
                  <p className="mt-2 rounded-lg bg-slate-50 p-2 text-xs text-slate-700">{t.output_summary}</p>
                )}
                {t.error_message && (
                  <p className="mt-2 rounded-lg bg-rose-50 p-2 text-xs text-rose-700">{t.error_message}</p>
                )}
                <div className="mt-2 flex gap-2">
                  {t.state === "FAILED" && (
                    <button
                      type="button"
                      onClick={() => executionService.retryTask(executionId, t.task_execution_id).then(loadData)}
                      className="rounded-lg bg-slate-900 px-3 py-1 text-xs font-semibold text-white"
                    >
                      Retry Task
                    </button>
                  )}
                  {t.state === "WAITING_FOR_APPROVAL" && (
                    <button
                      type="button"
                      onClick={() => executionService.approveTask(executionId, t.task_execution_id).then(loadData)}
                      className="rounded-lg bg-emerald-600 px-3 py-1 text-xs font-semibold text-white"
                    >
                      Approve Task
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="mb-3 text-base font-semibold text-slate-900">Tool Activity ({toolCalls.length})</h2>
            <div className="max-h-72 space-y-2 overflow-y-auto text-xs">
              {toolCalls.map((tc) => (
                <div key={tc.tool_call_id} className="rounded-lg bg-slate-50 p-3">
                  <div className="flex justify-between font-semibold text-slate-800">
                    <span>{tc.tool_name} ({tc.agent_id})</span>
                    <span>{tc.status} · {tc.duration_ms}ms</span>
                  </div>
                  <div className="mt-1 text-slate-600">{tc.output_summary || tc.error_details}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="mb-3 text-base font-semibold text-slate-900">Agent Messages ({messages.length})</h2>
            <div className="max-h-72 space-y-2 overflow-y-auto text-xs">
              {messages.map((m) => (
                <div key={m.message_id} className="rounded-lg bg-slate-50 p-3">
                  <div className="font-semibold text-slate-800">
                    {m.sender_agent_id} → {m.receiver_agent_id} [{m.message_type}]
                  </div>
                  <div className="mt-1 text-slate-600">Task {m.related_task_id}</div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="mb-3 text-base font-semibold text-slate-900">Artifacts ({artifacts.length})</h2>
            <div className="space-y-2 text-xs">
              {artifacts.map((a) => (
                <div key={a.artifact_id} className="flex items-center justify-between rounded-lg bg-slate-50 p-3">
                  <div>
                    <div className="font-semibold text-slate-900">{a.file_name}</div>
                    <div className="text-slate-500">{a.agent_id} · {a.size_bytes} bytes</div>
                  </div>
                  <a
                    href={executionService.artifactDownloadUrl(a.artifact_id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 font-semibold text-white"
                  >
                    <Download className="h-3.5 w-3.5" /> Download
                  </a>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="mb-3 text-base font-semibold text-slate-900">Execution Events ({events.length})</h2>
            <div className="max-h-64 space-y-1.5 overflow-y-auto text-xs text-slate-700">
              {events.map((ev) => (
                <div key={ev.event_id} className="rounded bg-slate-50 px-3 py-1.5">
                  <span className="font-mono font-semibold text-indigo-700">{ev.event_type}</span> — {ev.message}
                </div>
              ))}
            </div>
          </div>
        </div>

        {report && (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">Final Execution Report</h2>
            <p className="mt-2 text-sm text-slate-700">{report.executive_summary}</p>
            <div className="mt-4 grid gap-4 md:grid-cols-2 text-xs">
              <div>
                <div className="font-semibold text-slate-800">Key Findings</div>
                <ul className="mt-1 list-disc pl-4 text-slate-600">
                  {report.key_findings.map((f, i) => <li key={i}>{f}</li>)}
                </ul>
              </div>
              <div>
                <div className="font-semibold text-slate-800">Assumptions & Limitations</div>
                <ul className="mt-1 list-disc pl-4 text-slate-600">
                  {report.assumptions.map((a, i) => <li key={i}>{a}</li>)}
                  {report.limitations.map((l, i) => <li key={`lim-${i}`}>{l}</li>)}
                </ul>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
