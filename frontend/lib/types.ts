export type Stage = "plan" | "codegen" | "simlog" | "done" | "stored" | "error";
export type FrameworkTarget = "langgraph" | "crewai" | "openai_agents" | "google_adk";

export interface ProviderConfig {
  provider?: string;
  model?: string;
  api_key?: string;
}

export interface Telemetry {
  provider: string;
  model: string;
  stages: Record<string, { ms: number; tokens: number }>;
  total_ms: number;
  total_tokens: number;
  est_cost_usd: number;
}

export interface SpecSummary {
  id: string;
  prompt: string;
  created_at: string;
}

export interface StreamEvent {
  stage: Stage;
  status?: "running" | "repairing" | "complete" | "error";
  data?: Partial<Spec> | null;
  id?: string;
  attempt?: number;
  detail?: string;
  repairs?: number;
  fallback?: boolean;
  warning?: string;
  error?: string;
}

export interface Agent {
  id: string;
  name: string;
  role: string;
  responsibilities: string[];
  tools: string[];
  icon: string;
}
export interface Tool {
  id: string;
  name: string;
  type: string;
  description: string;
  rationale: string;
}
export interface WfNode {
  id: string;
  agentId: string | null;
  label: string;
  type: "start" | "agent" | "tool" | "decision" | "end";
}
export interface WfEdge {
  source: string;
  target: string;
  label: string;
  condition: string | null;
}
export interface LogLine {
  ts: string;
  agent: string;
  level: "info" | "success" | "warn" | "tool";
  msg: string;
  state_diff?: Record<string, any>;
}
export interface Spec {
  id?: string;
  parent_id?: string;
  prompt?: string;
  analysis?: {
    objective: string;
    inputs: string[];
    outputs: string[];
    constraints: string[];
    complexity: string;
  };
  agents?: Agent[];
  tools?: Tool[];
  workflow?: { nodes: WfNode[]; edges: WfEdge[] };
  memory?: { type: string; schema: { key: string; type: string; writtenBy: string }[] };
  code?: string;
  files?: Record<string, string>;
  simulation?: LogLine[];
  telemetry?: Telemetry;
}
