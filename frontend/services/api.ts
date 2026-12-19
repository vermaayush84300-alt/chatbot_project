import type {
  AgentAvailability,
  AgentDefinition,
  DatasetSummary,
  ExecutionPlan,
  HealthStatus,
  PlanSummary,
  Priority,
  TaskNode,
} from "@/types/planning";

// All browser requests use the same origin. Next.js forwards /api to the backend.
export const API_BASE_URL = "";

export class ApiRequestError extends Error {
  category?: string;
  retryable?: boolean;
  retryAfterSeconds?: number;

  constructor(message: string, options?: { category?: string; retryable?: boolean; retryAfterSeconds?: number }) {
    super(message);
    this.name = "ApiRequestError";
    this.category = options?.category;
    this.retryable = options?.retryable;
    this.retryAfterSeconds = options?.retryAfterSeconds;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiRequestError("Cannot reach OpenCrewBot. Start the backend, then refresh the page.", { category: "BACKEND_UNAVAILABLE", retryable: true });
  }
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let errorOptions: ConstructorParameters<typeof ApiRequestError>[1];
    const rawBody = await res.text();
    try {
      const body = JSON.parse(rawBody);
      if (typeof body?.detail === "string") {
        message = body.detail;
      } else if (body?.detail?.message) {
        const errs = Array.isArray(body.detail.validation_errors)
          ? ` — ${body.detail.validation_errors.join("; ")}`
          : "";
        message = `${body.detail.message}${errs}`;
        errorOptions = {
          category: body.detail.category,
          retryable: body.detail.retryable,
          retryAfterSeconds: body.detail.retry_after_seconds,
        };
      }
    } catch {
      if (res.status >= 500 && (rawBody.includes("<html") || rawBody.trim() === "Internal Server Error")) {
        message = "OpenCrewBot could not complete the request. Please retry.";
        errorOptions = { category: "BACKEND_REQUEST_FAILED", retryable: true };
      } else if (rawBody) message = rawBody.slice(0, 500);
    }
    throw new ApiRequestError(message, errorOptions);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const chiefOfStaffApi = {
  getHealth: () => request<HealthStatus>("/api/chief-of-staff/health"),
  getDatasetSummary: () => request<DatasetSummary>("/api/chief-of-staff/datasets/summary"),
  getAgents: () => request<AgentDefinition[]>("/api/chief-of-staff/agents"),
  registerAgent: (payload: {
    agent_name: string;
    description: string;
    capabilities: string[];
    supported_task_types: string[];
    expected_output: string;
  }) =>
    request<AgentDefinition>("/api/chief-of-staff/agents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAgentAvailability: (agentId: string, availability: AgentAvailability) =>
    request<AgentDefinition>(`/api/chief-of-staff/agents/${encodeURIComponent(agentId)}`, {
      method: "PATCH",
      body: JSON.stringify({ availability }),
    }),
  getPlans: () => request<PlanSummary[]>("/api/chief-of-staff/plans"),
  getPlan: (planId: string) =>
    request<ExecutionPlan>(`/api/chief-of-staff/plans/${encodeURIComponent(planId)}`),
  createPlan: (payload: {
    instruction: string;
    constraints: string[];
    priority?: Priority;
    deadline?: string;
    use_llm?: boolean;
  }) =>
    request<ExecutionPlan>("/api/chief-of-staff/plan", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updatePlan: (
    planId: string,
    payload: {
      goal?: string;
      priority?: Priority;
      constraints?: string[];
      tasks?: TaskNode[];
      regenerate?: boolean;
    },
  ) =>
    request<ExecutionPlan>(`/api/chief-of-staff/plans/${encodeURIComponent(planId)}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  approvePlan: (planId: string, reviewer: string, comment: string) =>
    request<ExecutionPlan>(`/api/chief-of-staff/plans/${encodeURIComponent(planId)}/approve`, {
      method: "POST",
      body: JSON.stringify({ reviewer, comment }),
    }),
  rejectPlan: (planId: string, reviewer: string, reason: string) =>
    request<ExecutionPlan>(`/api/chief-of-staff/plans/${encodeURIComponent(planId)}/reject`, {
      method: "POST",
      body: JSON.stringify({ reviewer, reason }),
    }),
  chatWithAgent: (agentId: string, messages: Array<{ role: "user" | "assistant"; content: string }>, conversationId?: string | null) =>
    request<{
      content: string;
      agent_id: string;
      agent_name: string;
      provider: string;
      model: string;
      request_id: string;
      latency_ms: number;
      usage: Record<string, unknown>;
      conversation_id: string | null;
    }>(`/api/v1/chat/agents/${encodeURIComponent(agentId)}`, {
      method: "POST",
      body: JSON.stringify({ messages, conversation_id: conversationId || undefined }),
    }),
  listChatConversations: (agentId: string) =>
    request<Array<{ conversation_id: string; agent_id: string; title: string; created_at: string; updated_at: string }>>(
      `/api/v1/chat/conversations?agent_id=${encodeURIComponent(agentId)}`,
    ),
  getChatMessages: (conversationId: string) =>
    request<Array<{ message_id: string; role: string; content: string; provider?: string | null; model?: string | null; created_at: string }>>(
      `/api/v1/chat/conversations/${encodeURIComponent(conversationId)}/messages`,
    ),
  deleteChatConversation: (conversationId: string) =>
    request<void>(`/api/v1/chat/conversations/${encodeURIComponent(conversationId)}`, { method: "DELETE" }),
};
