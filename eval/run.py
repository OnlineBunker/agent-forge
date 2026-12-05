from __future__ import annotations
import argparse
import ast
import asyncio
from collections import deque
import json
import math
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

import orchestrator  # noqa: E402


def check_schema(spec: dict) -> bool:
    req = ("analysis", "agents", "tools", "workflow", "memory")
    if not all(isinstance(spec.get(k), dict if k in ("analysis", "workflow", "memory") else list) for k in req):
        return False
    a = spec["analysis"]
    if not isinstance(a.get("objective"), str) or not all(
        isinstance(a.get(k), list) for k in ("inputs", "outputs", "constraints")
    ):
        return False
    if not spec["agents"] or not all(
        isinstance(ag.get("id"), str) and isinstance(ag.get("name"), str) for ag in spec["agents"]
    ):
        return False
    wf = spec["workflow"]
    if not isinstance(wf.get("nodes"), list) or not isinstance(wf.get("edges"), list):
        return False
    mem = spec["memory"]
    return isinstance(mem.get("type"), str) and isinstance(mem.get("schema"), list)


def check_graph_integrity(spec: dict) -> bool:
    nodes = spec.get("workflow", {}).get("nodes") or []
    edges = spec.get("workflow", {}).get("edges") or []
    agent_ids = {a.get("id") for a in spec.get("agents") or []}
    node_ids = {n.get("id") for n in nodes}

    starts = [n["id"] for n in nodes if n.get("type") == "start"]
    ends = [n["id"] for n in nodes if n.get("type") == "end"]
    if not starts or not ends:
        return False

    for n in nodes:
        if n.get("agentId") is not None and n["agentId"] not in agent_ids:
            return False
    for m in spec.get("memory", {}).get("schema") or []:
        if m.get("writtenBy") not in agent_ids:
            return False

    adj: dict[str, list[str]] = {nid: [] for nid in node_ids}
    for e in edges:
        if e.get("source") not in node_ids or e.get("target") not in node_ids:
            return False
        adj[e["source"]].append(e["target"])

    for n in nodes:
        if n.get("type") == "decision" and len(adj[n["id"]]) < 2:
            return False

    seen: set[str] = set()
    q = deque(starts)
    seen.update(starts)
    while q:
        cur = q.popleft()
        for nxt in adj[cur]:
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return seen == node_ids


def check_ast_compile(code: str) -> bool:
    try:
        tree = ast.parse(code)
        compile(tree, "<agent>", "exec")
        return True
    except SyntaxError:
        return False


def check_isomorphism(spec: dict, code: str) -> tuple[bool, dict[str, bool]]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return False, {"state_keys": False, "agent_nodes": False, "decision_edges": False}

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

    expected_keys = {m["key"] for m in spec.get("memory", {}).get("schema") or []}
    expected_agents = {a["id"] for a in spec.get("agents") or []}
    decision_nodes = [n for n in spec.get("workflow", {}).get("nodes") or [] if n.get("type") == "decision"]

    ok_keys = expected_keys <= state_keys
    ok_agents = expected_agents <= fn_names and expected_agents <= added_nodes
    ok_decisions = all((n.get("id") in cond_sources or n.get("agentId") in cond_sources) for n in decision_nodes)
    details = {"state_keys": ok_keys, "agent_nodes": ok_agents, "decision_edges": ok_decisions}
    return all(details.values()), details


def check_trace_grounding(spec: dict, sim: list[dict]) -> bool:
    if not isinstance(sim, list) or not sim:
        return False
    agent_names = {a.get("name") for a in spec.get("agents") or []} | {"System", "Decision"}
    mem_keys = {m.get("key") for m in spec.get("memory", {}).get("schema") or []}

    prev_ts = ""
    for line in sim:
        ts = line.get("ts", "")
        if not isinstance(ts, str) or ts < prev_ts:
            return False
        prev_ts = ts
        if line.get("agent") not in agent_names:
            return False
        for key in re.findall(r"memory\[['\"]([a-zA-Z0-9_]+)['\"]\]", line.get("msg", "")):
            if key not in mem_keys:
                return False
    return True


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, math.ceil((p / 100.0) * len(s)) - 1)
    return s[max(0, idx)]


async def eval_one(item: dict, mode: str) -> dict:
    t0 = time.perf_counter()
    spec: dict = {}
    fallbacks = 0
    async for ev in orchestrator.run_pipeline(item["prompt"]):
        if ev.get("fallback"):
            fallbacks += 1
        if ev.get("status") == "complete" and isinstance(ev.get("data"), dict):
            spec.update(ev["data"])
    latency_ms = (time.perf_counter() - t0) * 1000.0

    code = spec.get("code", "")
    sim = spec.get("simulation", [])
    iso_ok, iso_parts = check_isomorphism(spec, code)

    return {
        "id": item["id"],
        "domain": item["domain"],
        "mode": mode,
        "latency_ms": round(latency_ms, 2),
        "fallbacks": fallbacks,
        "schema_ok": check_schema(spec),
        "graph_ok": check_graph_integrity(spec),
        "ast_ok": check_ast_compile(code),
        "iso_ok": iso_ok,
        "iso_parts": iso_parts,
        "trace_ok": check_trace_grounding(spec, sim),
    }


async def main_async(mode: str, label: str) -> None:
    prompts = json.loads((Path(__file__).parent / "prompts.json").read_text())

    if mode == "mock":
        orchestrator.detect_provider = lambda: None

        async def no_sleep(_delay: float) -> None:
            return None

        orchestrator.asyncio.sleep = no_sleep
    elif not orchestrator.detect_provider():
        raise SystemExit("--mode live requires an API key env var (GEMINI_API_KEY, GROQ_API_KEY, ANTHROPIC_API_KEY, or OPENAI_API_KEY)")

    results = [await eval_one(p, mode) for p in prompts]
    n = len(results)
    pct = lambda k: 100.0 * sum(1 for r in results if r[k]) / n
    latencies = [r["latency_ms"] for r in results]

    summary = {
        "mode": mode,
        "provider": orchestrator.detect_provider() or "offline-mock",
        "prompts": n,
        "schema_conformance_pct": round(pct("schema_ok"), 1),
        "graph_integrity_pct": round(pct("graph_ok"), 1),
        "ast_compile_pct": round(pct("ast_ok"), 1),
        "isomorphism_pct": round(pct("iso_ok"), 1),
        "trace_grounding_pct": round(pct("trace_ok"), 1),
        "latency_p50_ms": round(percentile(latencies, 50), 2),
        "latency_p95_ms": round(percentile(latencies, 95), 2),
    }

    eval_dir = Path(__file__).parent
    (eval_dir / f"{label}.json").write_text(
        json.dumps({"summary": summary, "results": results}, indent=2) + "\n"
    )

    baseline_file = eval_dir / "baseline.json"
    if label != "baseline" and baseline_file.exists():
        b = json.loads(baseline_file.read_text())["summary"]
        md = "\n".join([
            "# Agent Forge Benchmarks",
            "",
            f"Evaluated across **{n}** multi-domain prompts (`mode={summary['provider']}`).",
            "",
            f"| Metric | Phase 0 (v1) | {label} |",
            "| --- | --- | --- |",
            f"| Schema Conformance | {b['schema_conformance_pct']}% | {summary['schema_conformance_pct']}% |",
            f"| Graph Structural Integrity | {b['graph_integrity_pct']}% | {summary['graph_integrity_pct']}% |",
            f"| AST Compile Rate | {b['ast_compile_pct']}% | {summary['ast_compile_pct']}% |",
            f"| Spec-to-Code Isomorphism | {b['isomorphism_pct']}% | {summary['isomorphism_pct']}% |",
            f"| Trace Grounding | {b['trace_grounding_pct']}% | {summary['trace_grounding_pct']}% |",
            f"| Latency p50 / p95 | {b['latency_p50_ms']} ms / {b['latency_p95_ms']} ms | {summary['latency_p50_ms']} ms / {summary['latency_p95_ms']} ms |",
            "",
            "Reproduce: `backend/.venv/bin/python -m eval.run --mode mock`",
            "",
        ])
    else:
        md = "\n".join([
            "# Agent Forge Benchmarks",
            "",
            f"Phase 0 baseline across **{n}** multi-domain prompts (`mode={summary['provider']}`).",
            "",
            "| Metric | Score |",
            "| --- | --- |",
            f"| Schema Conformance | {summary['schema_conformance_pct']}% |",
            f"| Graph Structural Integrity | {summary['graph_integrity_pct']}% |",
            f"| AST Compile Rate | {summary['ast_compile_pct']}% |",
            f"| Spec-to-Code Isomorphism | {summary['isomorphism_pct']}% |",
            f"| Trace Grounding | {summary['trace_grounding_pct']}% |",
            f"| Latency p50 / p95 | {summary['latency_p50_ms']} ms / {summary['latency_p95_ms']} ms |",
            "",
            "Reproduce: `backend/.venv/bin/python -m eval.run --mode mock`",
            "",
        ])
    (ROOT / "BENCHMARKS.md").write_text(md)
    print(json.dumps(summary, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("mock", "live"), default="mock")
    default_label = "phase1" if (Path(__file__).parent / "baseline.json").exists() else "baseline"
    ap.add_argument("--label", default=default_label)
    args = ap.parse_args()
    asyncio.run(main_async(args.mode, args.label))


if __name__ == "__main__":
    main()
