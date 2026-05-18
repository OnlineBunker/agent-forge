export type Stage = "plan" | "codegen" | "simlog" | "done" | "stored";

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
}
export interface Spec {
  id?: string;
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
  simulation?: LogLine[];
}
