from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
import tempfile

_SHIM_GRAPH = '''from __future__ import annotations
import time

END = "__end__"
TRACE: list[dict] = []


class _CompiledGraph:
    def __init__(self, nodes, edges, cond_edges, entry):
        self.nodes = nodes
        self.edges = edges
        self.cond_edges = cond_edges
        self.entry = entry

    def invoke(self, initial_state: dict) -> dict:
        TRACE.clear()
        t0 = time.perf_counter()

        def stamp():
            dt = max(0.001, time.perf_counter() - t0)
            return f"{int(dt // 60):02d}:{dt % 60:04.1f}"

        TRACE.append({"ts": "00:00.0", "agent": "System", "level": "info", "msg": "Starting sandboxed StateGraph dry-run"})
        state = dict(initial_state or {})
        cur = self.entry
        steps = 0
        while cur and cur != END and steps < 25:
            steps += 1
            fn = self.nodes.get(cur)
            if fn is None:
                raise KeyError(f"Unknown graph node: {cur}")
            before = dict(state)
            out = fn(dict(state))
            if isinstance(out, dict):
                state.update(out)
            diff = {k: state[k] for k in state if k not in before or before[k] != state[k]}
            msg = f"Updated {', '.join(diff.keys())}" if diff else "Executed step (no state change)"
            entry = {"ts": stamp(), "agent": cur, "level": "success" if diff else "info", "msg": msg}
            if diff:
                entry["state_diff"] = diff
            TRACE.append(entry)

            if cur in self.cond_edges:
                router, mapping = self.cond_edges[cur]
                branch = router(dict(state))
                nxt = mapping.get(branch, END) if mapping else branch
                TRACE.append({
                    "ts": stamp(),
                    "agent": "Decision",
                    "level": "tool",
                    "msg": f"Branch '{branch}' -> {nxt}",
                })
                cur = nxt
            else:
                cur = self.edges.get(cur, END)

        if steps >= 25:
            TRACE.append({"ts": stamp(), "agent": "System", "level": "warn", "msg": "Stopped after 25-step loop guard"})
        TRACE.append({"ts": stamp(), "agent": "System", "level": "success", "msg": f"Dry-run complete ({steps} steps)"})
        return state


class StateGraph:
    def __init__(self, _state_type=None):
        self._nodes = {}
        self._edges = {}
        self._cond_edges = {}
        self._entry = None

    def add_node(self, name: str, fn):
        self._nodes[name] = fn

    def set_entry_point(self, name: str):
        self._entry = name

    def add_edge(self, src: str, dst: str):
        self._edges[src] = dst

    def add_conditional_edges(self, src: str, router, mapping=None):
        self._cond_edges[src] = (router, mapping or {})

    def compile(self):
        return _CompiledGraph(self._nodes, self._edges, self._cond_edges, self._entry)
'''

_RUNNER = '''import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import langgraph.graph as lg
import agent

app = agent.build_graph()
app.invoke({})
print(json.dumps(lg.TRACE))
'''


def run_dry_run(spec: dict, code: str, timeout: float = 5.0) -> list[dict]:
    """Execute generated agent code in an isolated subprocess with a StateGraph shim."""
    agent_names = {a["id"]: a["name"] for a in spec.get("agents") or []}
    decision_labels = {
        n["id"]: n.get("label", n["id"])
        for n in spec.get("workflow", {}).get("nodes") or []
        if n.get("type") == "decision"
    }

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "langgraph").mkdir()
        (root / "langgraph" / "__init__.py").write_text("")
        (root / "langgraph" / "graph.py").write_text(_SHIM_GRAPH)
        (root / "agent.py").write_text(code)
        (root / "_runner.py").write_text(_RUNNER)

        proc = subprocess.run(
            [sys.executable, "-I", "_runner.py"],
            cwd=root,
            timeout=timeout,
            capture_output=True,
            text=True,
            env={"PATH": "", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout).strip().splitlines()[-1:] or ["exit non-zero"]
            raise RuntimeError(f"Sandbox failed: {err[0]}")

        trace = json.loads(proc.stdout.strip().splitlines()[-1])

    for entry in trace:
        raw_agent = entry.get("agent", "")
        if raw_agent in agent_names:
            entry["agent"] = agent_names[raw_agent]
        elif raw_agent in decision_labels:
            entry["agent"] = "Decision"
            entry["msg"] = f"[{decision_labels[raw_agent]}] {entry.get('msg', '')}".strip()
    return trace
