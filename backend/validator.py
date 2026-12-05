from __future__ import annotations
import ast
from collections import deque
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Analysis(BaseModel):
    objective: str
    inputs: list[str]
    outputs: list[str]
    constraints: list[str]
    complexity: Literal["low", "medium", "high"]


class Agent(BaseModel):
    id: str
    name: str
    role: str
    responsibilities: list[str]
    tools: list[str]
    icon: str


class Tool(BaseModel):
    id: str
    name: str
    type: str
    description: str
    rationale: str


class WfNode(BaseModel):
    id: str
    agentId: str | None = None
    label: str
    type: Literal["start", "agent", "tool", "decision", "end"]


class WfEdge(BaseModel):
    source: str
    target: str
    label: str = ""
    condition: str | None = None


class Workflow(BaseModel):
    nodes: list[WfNode]
    edges: list[WfEdge]


class MemoryField(BaseModel):
    key: str
    type: str
    writtenBy: str


class Memory(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    type: str
    schema_: list[MemoryField] = Field(alias="schema")


class PlanSpec(BaseModel):
    analysis: Analysis
    agents: list[Agent]
    tools: list[Tool]
    workflow: Workflow
    memory: Memory

    @model_validator(mode="after")
    def check_invariants(self) -> PlanSpec:
        if not self.agents:
            raise ValueError("at least one agent is required")

        raw_agent_ids = [a.id for a in self.agents]
        if len(raw_agent_ids) != len(set(raw_agent_ids)):
            raise ValueError("duplicate agent ids")
        agent_ids = set(raw_agent_ids)
        node_ids = [n.id for n in self.workflow.nodes]
        if len(node_ids) != len(set(node_ids)):
            raise ValueError("duplicate workflow node ids")
        node_set = set(node_ids)

        starts = [n.id for n in self.workflow.nodes if n.type == "start"]
        ends = [n.id for n in self.workflow.nodes if n.type == "end"]
        if not starts or not ends:
            raise ValueError("workflow must contain both start and end nodes")

        for n in self.workflow.nodes:
            if n.agentId is not None and n.agentId not in agent_ids:
                raise ValueError(f"node '{n.id}' references unknown agentId '{n.agentId}'")

        for m in self.memory.schema_:
            if m.writtenBy not in agent_ids:
                raise ValueError(f"memory key '{m.key}' writtenBy unknown agent '{m.writtenBy}'")

        adj: dict[str, list[str]] = {nid: [] for nid in node_set}
        for e in self.workflow.edges:
            if e.source not in node_set or e.target not in node_set:
                raise ValueError(f"edge '{e.source} -> {e.target}' references unknown node")
            adj[e.source].append(e.target)

        for n in self.workflow.nodes:
            if n.type == "decision" and len(adj[n.id]) < 2:
                raise ValueError(f"decision node '{n.id}' must have at least 2 outgoing edges")

        seen: set[str] = set(starts)
        q = deque(starts)
        while q:
            cur = q.popleft()
            for nxt in adj[cur]:
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        orphans = sorted(node_set - seen)
        if orphans:
            raise ValueError(f"unreachable workflow nodes: {orphans}")

        return self


def validate_plan(spec: dict) -> dict:
    return PlanSpec.model_validate(spec).model_dump(by_alias=True)


def validate_code(spec: dict, code: str) -> list[str]:
    try:
        tree = ast.parse(code)
        compile(tree, "<agent>", "exec")
    except SyntaxError as e:
        return [f"syntax error at line {e.lineno}: {e.msg}"]

    state_keys: set[str] = set()
    fn_names: set[str] = set()
    added_nodes: set[str] = set()
    cond_sources: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "AgentState":
            for stmt in node.body:
                if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                    state_keys.add(stmt.target.id)
        elif isinstance(node, ast.FunctionDef):
            fn_names.add(node.name)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "add_node" and node.args and isinstance(node.args[0], ast.Constant):
                added_nodes.add(str(node.args[0].value))
            elif node.func.attr == "add_conditional_edges" and node.args and isinstance(node.args[0], ast.Constant):
                cond_sources.add(str(node.args[0].value))

    errors: list[str] = []
    expected_keys = {m["key"] for m in spec.get("memory", {}).get("schema") or []}
    missing_keys = sorted(expected_keys - state_keys)
    if missing_keys:
        errors.append(f"AgentState missing keys: {missing_keys}")

    for a in spec.get("agents") or []:
        aid = a["id"]
        if aid not in fn_names:
            errors.append(f"missing agent function '{aid}'")
        if aid not in added_nodes:
            errors.append(f"agent '{aid}' not registered via add_node")

    for n in spec.get("workflow", {}).get("nodes") or []:
        if n.get("type") == "decision":
            nid, aid = n.get("id"), n.get("agentId")
            if nid not in cond_sources and aid not in cond_sources:
                errors.append(f"decision node '{nid}' missing add_conditional_edges")

    return errors
