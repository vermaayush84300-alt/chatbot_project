export type ExecutionStatus =
  | "CREATED"
  | "INITIALIZING"
  | "READY"
  | "RUNNING"
  | "PAUSED"
  | "WAITING_FOR_APPROVAL"
  | "COMPLETED"
  | "PARTIALLY_COMPLETED"
  | "FAILED"
  | "CANCELLED";

export type TaskExecutionState =
  | "PENDING"
  | "DEPENDENCY_CHECK"
  | "READY"
  | "QUEUED"
  | "RUNNING"
  | "VALIDATING"
  | "COMPLETED"
  | "FAILED"
  | "RETRY_PENDING"
  | "BLOCKED"
  | "WAITING_FOR_APPROVAL"
  | "PAUSED"
  | "CANCELLED"
  | "SKIPPED";

export interface ExecutionSession {
  execution_id: string;
  source_plan_id: string;
  plan_version: string;
  original_objective: string;
  status: ExecutionStatus;
  current_stage: string;
  total_tasks: number;
  pending_tasks: number;
  running_tasks: number;
  completed_tasks: number;
  failed_tasks: number;
  blocked_tasks: number;
  cancelled_tasks: number;
  progress_percent: number;
  final_report_id: string | null;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExecutionTask {
  task_execution_id: string;
  execution_id: string;
  plan_task_id: string;
  description: string;
  objective: string;
  task_type: string;
  agent_id: string | null;
  agent_name: string | null;
  depends_on: string[];
  priority: string;
  expected_output: string;
  state: TaskExecutionState;
  attempt_count: number;
  error_message: string | null;
  output_summary: string | null;
  duration_ms: number | null;
}

export interface ToolCallRecord {
  tool_call_id: string;
  task_execution_id: string;
  agent_id: string;
  tool_name: string;
  sanitized_input: Record<string, unknown>;
  output_summary: string | null;
  status: string;
  duration_ms: number;
  error_details: string | null;
  created_at: string;
}

export interface AgentMessageRecord {
  message_id: string;
  sender_agent_id: string;
  receiver_agent_id: string;
  related_task_id: string;
  message_type: string;
  content: Record<string, unknown>;
  artifact_references: string[];
  created_at: string;
}

export interface ExecutionEventRecord {
  id: number;
  event_id: string;
  task_execution_id: string | null;
  event_type: string;
  message: string;
  created_at: string;
}

export interface TaskArtifactRecord {
  artifact_id: string;
  task_execution_id: string;
  agent_id: string;
  file_name: string;
  file_type: string;
  size_bytes: number;
  checksum_sha256: string;
  created_at: string;
}

export interface ExecutionReport {
  report_id: string;
  execution_id: string;
  source_plan_id: string;
  original_objective: string;
  final_status: string;
  executive_summary: string;
  completed_tasks: Array<Record<string, unknown>>;
  failed_tasks: Array<Record<string, unknown>>;
  blocked_tasks: Array<Record<string, unknown>>;
  agent_contributions: Record<string, string[]>;
  tool_usage_summary: Record<string, number>;
  key_findings: string[];
  generated_artifacts: Array<{ artifact_id: string; file_name: string; file_type: string; size_bytes: number }>;
  assumptions: string[];
  limitations: string[];
  recommendations: string[];
  duration_seconds: number;
}
