export type Priority = "low" | "medium" | "high" | "urgent";
export type AgentAvailability = "active" | "inactive" | "busy";
export type NavSection = "dashboard" | "workspace" | "workflow" | "approval" | "execution" | "memory" | "integrations" | "intelligence" | "operations" | "agents" | "history";

export interface AgentDefinition {
  agent_id: string;
  agent_name: string;
  description: string;
  capabilities: string[];
  supported_task_types: string[];
  required_input: string[];
  expected_output: string;
  availability: AgentAvailability;
  permissions: string[];
  assigned_task_count: number;
}

export interface WorkspaceRoom {
  room_id: string;
  name: string;
  topic: string;
  member_agent_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface TaskNode {
  task_id: string;
  description: string;
  objective: string;
  task_type: string;
  assigned_agent: string | null;
  assigned_agent_name: string | null;
  assignment_explanation: string;
  missing_capabilities: string[];
  human_intervention_required: boolean;
  required_capabilities: string[];
  required_inputs: string[];
  expected_output: string;
  depends_on: string[];
  priority: Priority;
  complexity: "low" | "medium" | "high";
  validation_criteria: string[];
  status: "pending" | "blocked" | "ready" | "unassigned";
}

export interface ApprovalRecord {
  id: number;
  plan_id: string;
  decision: string;
  reviewer: string;
  comment: string | null;
  decided_at: string;
}

export interface ExecutionPlan {
  plan_id: string;
  request_id: string;
  original_instruction: string;
  goal: string;
  domain: string;
  summary: string;
  status: string;
  priority: Priority;
  deadline: string | null;
  constraints: string[];
  requirements: string[];
  deliverables: string[];
  missing_information: string[];
  tasks: TaskNode[];
  execution_order: string[];
  parallel_groups: string[][];
  blocked_tasks: string[];
  dag_valid: boolean;
  validation_errors: string[];
  approval_required: boolean;
  planner_mode: string;
  llm_provider: string;
  created_at: string;
  updated_at: string;
  approval_records: ApprovalRecord[];
}

export interface PlanSummary {
  plan_id: string;
  goal: string;
  domain: string;
  status: string;
  priority: Priority;
  task_count: number;
  dag_valid: boolean;
  planner_mode: string;
  created_at: string;
  updated_at: string;
}

export interface HealthStatus {
  status: string;
  module: string;
  database: string;
  agent_count: number;
  total_plans: number;
  pending_approvals: number;
  llm_provider_configured: string;
  llm_model: string;
  llm_available: boolean;
  taskbench_processed_available: boolean;
}

export interface DatasetSummary {
  taskbench: {
    dataset: string;
    total_raw_records: number;
    total_valid_normalized_records: number;
    counts_by_config: Record<string, number>;
    counts_by_graph_type: Record<string, number>;
    dag_valid_count: number;
    parallel_branch_count: number;
  } | null;
  evaluation: {
    dataset_name: string | null;
    scenario_count: number;
    source: string | null;
  };
}
