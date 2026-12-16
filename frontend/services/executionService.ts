import { API_BASE_URL } from "@/services/api";
import type {
  AgentMessageRecord,
  ExecutionEventRecord,
  ExecutionReport,
  ExecutionSession,
  ExecutionTask,
  TaskArtifactRecord,
  ToolCallRecord,
} from "@/types/execution";

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") msg = body.detail;
    } catch {}
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export const executionService = {
  listExecutions: () => req<ExecutionSession[]>("/api/executions"),
  getAnalytics: () =>
    req<{
      total_executions: number;
      status_distribution: Record<string, number>;
      total_tasks: number;
      total_tool_calls: number;
      total_artifacts: number;
    }>("/api/executions/analytics/summary"),
  createFromPlan: (planId: string) =>
    req<ExecutionSession>(`/api/executions/from-plan/${encodeURIComponent(planId)}`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
  getExecution: (id: string) => req<ExecutionSession>(`/api/executions/${encodeURIComponent(id)}`),
  start: (id: string) => req<ExecutionSession>(`/api/executions/${encodeURIComponent(id)}/start`, { method: "POST" }),
  pause: (id: string) => req<ExecutionSession>(`/api/executions/${encodeURIComponent(id)}/pause`, { method: "POST" }),
  resume: (id: string) => req<ExecutionSession>(`/api/executions/${encodeURIComponent(id)}/resume`, { method: "POST" }),
  cancel: (id: string) => req<ExecutionSession>(`/api/executions/${encodeURIComponent(id)}/cancel`, { method: "POST" }),
  getTasks: (id: string) => req<ExecutionTask[]>(`/api/executions/${encodeURIComponent(id)}/tasks`),
  retryTask: (execId: string, taskId: string) =>
    req<ExecutionTask>(`/api/executions/${encodeURIComponent(execId)}/tasks/${encodeURIComponent(taskId)}/retry`, {
      method: "POST",
    }),
  approveTask: (execId: string, taskId: string) =>
    req<ExecutionTask>(`/api/executions/${encodeURIComponent(execId)}/tasks/${encodeURIComponent(taskId)}/approve`, {
      method: "POST",
      body: JSON.stringify({ reviewer: "Human Reviewer", comment: "Approved in Execution Console" }),
    }),
  getToolCalls: (id: string) => req<ToolCallRecord[]>(`/api/executions/${encodeURIComponent(id)}/tool-calls`),
  getMessages: (id: string) => req<AgentMessageRecord[]>(`/api/executions/${encodeURIComponent(id)}/messages`),
  getEvents: (id: string) => req<ExecutionEventRecord[]>(`/api/executions/${encodeURIComponent(id)}/events`),
  getArtifacts: (id: string) => req<TaskArtifactRecord[]>(`/api/executions/${encodeURIComponent(id)}/artifacts`),
  getReport: (id: string) => req<ExecutionReport>(`/api/executions/${encodeURIComponent(id)}/report`),
  artifactDownloadUrl: (artifactId: string) =>
    `${API_BASE_URL}/api/artifacts/${encodeURIComponent(artifactId)}/download`,
};
