from __future__ import annotations
import copy

KEYWORD_TOOLS = {
    "github": ("github_api", "GitHub API", "api",
               "Reads issues, PRs and repo metadata via the GitHub REST API."),
    "issue": ("github_api", "GitHub API", "api",
              "Fetches and filters repository issues."),
    "slack": ("slack_api", "Slack API", "api",
              "Posts alerts and messages to Slack channels."),
    "email": ("smtp_mail", "Email / SMTP", "api",
              "Sends notification emails to stakeholders."),
    "alert": ("notifier", "Notifier", "service",
              "Dispatches priority alerts across channels."),
    "summar": ("llm_summarizer", "LLM Summarizer", "llm",
               "Condenses long text into actionable summaries."),
    "search": ("web_search", "Web Search", "api",
               "Retrieves fresh information from the web."),
    "database": ("sql_store", "SQL Store", "database",
                 "Persists structured records for later querying."),
    "scrape": ("web_scraper", "Web Scraper", "api",
               "Extracts structured data from web pages."),
    "sentiment": ("nlp_classifier", "NLP Classifier", "llm",
                  "Classifies tone, priority and intent."),
    "report": ("report_writer", "Report Writer", "llm",
               "Generates formatted reports and digests."),
}


def _pick_icon(text: str) -> str:
    for k, ic in [("github", "github"), ("issue", "github"),
                  ("search", "search"), ("summar", "brain"),
                  ("alert", "bell"), ("notif", "bell"), ("email", "mail"),
                  ("data", "database"), ("filter", "filter"),
                  ("report", "chart"), ("secur", "shield")]:
        if k in text:
            return ic
    return "brain"


def generate_spec(prompt: str) -> dict:
    p = prompt.lower()

    # ---- tool detection ----
    tools, seen = [], set()
    for kw, (tid, name, ttype, desc) in KEYWORD_TOOLS.items():
        if kw in p and tid not in seen:
            seen.add(tid)
            tools.append({"id": tid, "name": name, "type": ttype,
                           "description": desc,
                           "rationale": f"Selected because the request "
                           f"references '{kw}'. Chosen over heavier "
                           f"alternatives for fast, reliable integration."})
    if not tools:
        tools = [{"id": "llm_core", "name": "LLM Core", "type": "llm",
                  "description": "General reasoning and generation engine.",
                  "rationale": "No specialized tool implied; a general LLM "
                  "covers analysis, transformation and synthesis."}]

    tool_ids = [t["id"] for t in tools]

    # ---- agent design ----
    agents = [
        {"id": "agent_intake", "name": "Intake Coordinator",
         "role": "Parses the request and prepares the working context",
         "responsibilities": ["Validate and normalize the input",
                               "Extract entities and parameters",
                               "Initialize shared state"],
         "tools": [], "icon": "filter"},
        {"id": "agent_fetch", "name": "Data Retriever",
         "role": "Collects the raw data the system needs to operate on",
         "responsibilities": ["Call external sources",
                               "Handle pagination and rate limits",
                               "Write raw results to memory"],
         "tools": tool_ids[:1], "icon": _pick_icon(p)},
        {"id": "agent_process", "name": "Reasoning Engine",
         "role": "Transforms raw data into structured insight",
         "responsibilities": ["Analyze and rank items",
                               "Apply business rules",
                               "Produce structured output"],
         "tools": tool_ids, "icon": "brain"},
        {"id": "agent_act", "name": "Action Dispatcher",
         "role": "Takes action based on the reasoning engine's decisions",
         "responsibilities": ["Decide if action is required",
                               "Format the outbound payload",
                               "Deliver via the chosen channel"],
         "tools": tool_ids[-1:], "icon": "bell"},
    ]

    # ---- workflow graph ----
    nodes = [
        {"id": "start", "agentId": None, "label": "Request received",
         "type": "start"},
        {"id": "n_intake", "agentId": "agent_intake",
         "label": "Intake Coordinator", "type": "agent"},
        {"id": "n_fetch", "agentId": "agent_fetch",
         "label": "Data Retriever", "type": "agent"},
        {"id": "n_process", "agentId": "agent_process",
         "label": "Reasoning Engine", "type": "agent"},
        {"id": "n_decide", "agentId": "agent_act",
         "label": "Action required?", "type": "decision"},
        {"id": "n_act", "agentId": "agent_act",
         "label": "Action Dispatcher", "type": "agent"},
        {"id": "end", "agentId": None, "label": "Complete", "type": "end"},
    ]
    edges = [
        {"source": "start", "target": "n_intake", "label": "prompt",
         "condition": None},
        {"source": "n_intake", "target": "n_fetch", "label": "context",
         "condition": None},
        {"source": "n_fetch", "target": "n_process", "label": "raw_data[]",
         "condition": None},
        {"source": "n_process", "target": "n_decide", "label": "insights[]",
         "condition": None},
        {"source": "n_decide", "target": "n_act", "label": "yes",
         "condition": "priority >= threshold"},
        {"source": "n_decide", "target": "end", "label": "no",
         "condition": "nothing actionable"},
        {"source": "n_act", "target": "end", "label": "delivered",
         "condition": None},
    ]

    memory = {"type": "shared_state", "schema": [
        {"key": "context", "type": "dict", "writtenBy": "agent_intake"},
        {"key": "raw_data", "type": "list", "writtenBy": "agent_fetch"},
        {"key": "insights", "type": "list", "writtenBy": "agent_process"},
        {"key": "actions_taken", "type": "list", "writtenBy": "agent_act"},
    ]}

    analysis = {
        "objective": prompt.strip().rstrip(".") + ".",
        "inputs": ["Natural language request", "External data source"],
        "outputs": ["Structured insights", "Dispatched actions / alerts"],
        "constraints": ["No persistent datasets", "Fast turnaround",
                         "Graceful degradation on tool failure"],
        "complexity": "medium" if len(tools) > 1 else "low",
    }

    return {"analysis": analysis, "agents": agents, "tools": tools,
            "workflow": {"nodes": nodes, "edges": edges}, "memory": memory}


def generate_code(spec: dict) -> str:
    schema = spec.get("memory", {}).get("schema") or []
    agents = spec.get("agents") or []
    wf = spec.get("workflow") or {}
    nodes = wf.get("nodes") or []
    edges = wf.get("edges") or []

    state_keys = "\n".join(
        f"    {s['key']}: {_pytype(s['type'])}"
        for s in schema) or "    pass"

    writes_by_agent: dict[str, list[dict]] = {}
    for m in schema:
        writes_by_agent.setdefault(m.get("writtenBy", ""), []).append(m)

    fn_blocks: list[str] = []
    for a in agents:
        fn = a["id"]
        resp = " / ".join(a.get("responsibilities") or [])
        writes = []
        for m in writes_by_agent.get(fn, []):
            sample = _sample_value(m["type"], fn)
            writes.append(f'    state[{m["key"]!r}] = {sample}')
        write_block = "\n".join(writes) if writes else "    pass"
        fn_blocks.append(f'''def {fn}(state: AgentState) -> AgentState:
    """{a['name']} — {a['role']}.

    Responsibilities: {resp}
    """
    logging.info("[{a['name']}] running")
    # TODO: replace dry-run stub using tools: {a.get('tools') or 'none'}
{write_block}
    return state''')

    node_by_id = {n["id"]: n for n in nodes}
    decisions = [n for n in nodes if n.get("type") == "decision"]
    decision_ids = {n["id"] for n in decisions}
    extra_nodes = [n for n in nodes if n.get("type") in ("agent", "tool") and not n.get("agentId")]

    defined_fns = {a["id"] for a in agents}
    for n in [*decisions, *extra_nodes]:
        nid = n["id"]
        if nid in defined_fns:
            continue
        defined_fns.add(nid)
        fn_blocks.append(f'''def {nid}(state: AgentState) -> AgentState:
    """Pass-through node for '{n.get('label', nid)}'."""
    return state''')

    for d in decisions:
        did = d["id"]
        out_edges = [e for e in edges if e.get("source") == did]
        conds = "; ".join(
            f"{e.get('label') or i}: {e.get('condition') or e.get('target')}"
            for i, e in enumerate(out_edges)
        )
        default_key = (out_edges[0].get("label") or "branch_0") if out_edges else "end"
        fn_blocks.append(f'''def route_{did}(state: AgentState) -> str:
    """Route conditional branches for '{d.get('label', did)}'."""
    # TODO: evaluate conditions ({conds})
    return {default_key!r}''')

    fns = "\n\n\n".join(fn_blocks)

    def _target_name(nid: str) -> str | None:
        node = node_by_id.get(nid)
        if not node:
            return None
        if node.get("type") == "end":
            return "END"
        if node.get("type") == "decision":
            return nid
        return node.get("agentId") or nid

    wiring_lines: list[str] = []
    if agents or nodes:
        for a in agents:
            wiring_lines.append(f'    g.add_node("{a["id"]}", {a["id"]})')
        for n in [*decisions, *extra_nodes]:
            wiring_lines.append(f'    g.add_node("{n["id"]}", {n["id"]})')

        if edges and nodes:
            start_ids = {n["id"] for n in nodes if n.get("type") == "start"}
            start_edge = next((e for e in edges if e.get("source") in start_ids), None)
            entry = _target_name(start_edge["target"]) if start_edge else (agents[0]["id"] if agents else None)
            if entry and entry != "END":
                wiring_lines.append(f'    g.set_entry_point("{entry}")')

            seen_edges: set[tuple[str, str]] = set()
            for e in edges:
                src = e.get("source")
                if src in start_ids or src in decision_ids:
                    continue
                src_name = _target_name(src)
                dst_name = _target_name(e.get("target"))
                if not src_name or not dst_name or src_name == "END":
                    continue
                if (src_name, dst_name) in seen_edges:
                    continue
                seen_edges.add((src_name, dst_name))
                dst_expr = "END" if dst_name == "END" else f'"{dst_name}"'
                wiring_lines.append(f'    g.add_edge("{src_name}", {dst_expr})')

            for d in decisions:
                did = d["id"]
                out_edges = [e for e in edges if e.get("source") == did]
                if not out_edges:
                    continue
                branch_items: list[str] = []
                for i, e in enumerate(out_edges):
                    key = e.get("label") or f"branch_{i}"
                    dst_name = _target_name(e.get("target")) or "END"
                    dst_expr = "END" if dst_name == "END" else f'"{dst_name}"'
                    branch_items.append(f"{key!r}: {dst_expr}")
                wiring_lines.append(
                    f'    g.add_conditional_edges("{did}", route_{did}, {{{", ".join(branch_items)}}})'
                )
        elif agents:
            wiring_lines.append(f'    g.set_entry_point("{agents[0]["id"]}")')
            for i in range(len(agents) - 1):
                wiring_lines.append(
                    f'    g.add_edge("{agents[i]["id"]}", "{agents[i+1]["id"]}")')
            wiring_lines.append(f'    g.add_edge("{agents[-1]["id"]}", END)')

    graph_body = "\n".join(wiring_lines) or "    pass"

    return f'''"""Auto-generated multi-agent system.
Generated by Agent Forge. LangGraph-style scaffold — fill in the TODOs.
"""
from __future__ import annotations
import copy
import logging
from typing import TypedDict, List, Dict, Any
from langgraph.graph import StateGraph, END

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(message)s")


class AgentState(TypedDict, total=False):
{state_keys}


{fns}


def build_graph() -> Any:
    """Wire agents into an executable state graph."""
    g = StateGraph(AgentState)
{graph_body}
    return g.compile()


if __name__ == "__main__":
    app = build_graph()
    result = app.invoke({{}})
    logging.info("Final state: %s", result)
'''


def _pytype(t: str) -> str:
    return {"list": "List[Any]", "dict": "Dict[str, Any]",
            "str": "str", "int": "int"}.get(t, "Any")


def _sample_value(t: str, agent_id: str) -> str:
    return {
        "list": repr([{"source": agent_id, "status": "ok"}]),
        "dict": repr({"agent": agent_id, "status": "ok"}),
        "str": repr(f"{agent_id}_done"),
        "int": "1",
    }.get(t, repr(f"{agent_id}_ok"))


def refine_spec(spec: dict, instruction: str) -> dict:
    updated = copy.deepcopy({
        k: spec[k] for k in ("analysis", "agents", "tools", "workflow", "memory") if k in spec
    })
    inst = instruction.strip()
    low = inst.lower()

    obj = updated["analysis"]["objective"].rstrip(".")
    updated["analysis"]["objective"] = f"{obj}. Refined: {inst.rstrip('.')}."

    existing_tools = {t["id"] for t in updated["tools"]}
    added_tool = False
    for kw, (tid, name, ttype, desc) in KEYWORD_TOOLS.items():
        if kw in low and tid not in existing_tools:
            existing_tools.add(tid)
            updated["tools"].append({
                "id": tid, "name": name, "type": ttype, "description": desc,
                "rationale": f"Added via refinement because instruction references '{kw}'.",
            })
            updated["agents"][-1]["tools"].append(tid)
            added_tool = True

    nodes = updated["workflow"]["nodes"]
    edges = updated["workflow"]["edges"]
    agent_ids = {a["id"] for a in updated["agents"]}
    node_ids = {n["id"] for n in nodes}

    if ("approval" in low or "human" in low) and "agent_approval" not in agent_ids:
        updated["agents"].append({
            "id": "agent_approval",
            "name": "Approval Gate",
            "role": "Pauses for human confirmation before high-impact actions",
            "responsibilities": ["Present proposed action", "Await operator sign-off"],
            "tools": [],
            "icon": "shield",
        })
        updated["memory"]["schema"].append({
            "key": "approval_status", "type": "str", "writtenBy": "agent_approval",
        })
        end_id = next(n["id"] for n in nodes if n["type"] == "end")
        gate_id = "n_approval_gate"
        nodes.append({"id": gate_id, "agentId": "agent_approval", "label": "Human approval?", "type": "decision"})
        target_id = "n_act" if "n_act" in node_ids else None
        if target_id:
            for e in edges:
                if e["target"] == target_id:
                    e["target"] = gate_id
            edges.append({"source": gate_id, "target": target_id, "label": "approved", "condition": "approved == true"})
            edges.append({"source": gate_id, "target": end_id, "label": "rejected", "condition": "approved == false"})
        else:
            last_edge = next((e for e in reversed(edges) if e["target"] == end_id and e["source"] != "start"), None)
            if last_edge:
                last_edge["target"] = gate_id
            act_id = "n_approval_act"
            nodes.append({"id": act_id, "agentId": "agent_approval", "label": "Execute Approved", "type": "agent"})
            edges.append({"source": gate_id, "target": act_id, "label": "approved", "condition": "approved == true"})
            edges.append({"source": gate_id, "target": end_id, "label": "rejected", "condition": "approved == false"})
            edges.append({"source": act_id, "target": end_id, "label": "done", "condition": None})
        return updated

    if not added_tool:
        idx = len(updated["agents"]) + 1
        aid = f"agent_refine_{idx}"
        while aid in agent_ids:
            idx += 1
            aid = f"agent_refine_{idx}"
        nid = f"n_refine_{idx}"
        updated["agents"].append({
            "id": aid,
            "name": f"Refinement Specialist {idx}",
            "role": inst[:80],
            "responsibilities": [inst],
            "tools": [],
            "icon": "code",
        })
        updated["memory"]["schema"].append({
            "key": f"refined_output_{idx}", "type": "dict", "writtenBy": aid,
        })
        nodes.append({"id": nid, "agentId": aid, "label": f"Refine Step {idx}", "type": "agent"})
        anchor = next((n["id"] for n in nodes if n["type"] == "decision"), None) or next(n["id"] for n in nodes if n["type"] == "end")
        incoming = next((e for e in edges if e["target"] == anchor), None)
        if incoming:
            incoming["target"] = nid
            edges.append({"source": nid, "target": anchor, "label": "refined", "condition": None})

    return updated


def generate_simulation(spec: dict) -> list[dict]:
    agents = spec.get("agents") or []
    keys = [s["key"] for s in spec.get("memory", {}).get("schema") or []]
    tools = spec.get("tools") or []
    log = []
    t = 0.0

    def add(agent, level, msg, dt):
        nonlocal t
        t += dt
        log.append({"ts": f"{int(t//60):02d}:{t % 60:04.1f}",
                    "agent": agent, "level": level, "msg": msg})

    add("System", "info", "Booting multi-agent runtime…", 0.3)
    add("System", "info",
        f"Loaded {len(agents)} agents, {len(tools)} tools", 0.4)
    for i, a in enumerate(agents):
        add(a["name"], "info", f"Activated — {a['role'].lower()}", 0.6)
        if a.get("tools"):
            add(a["name"], "tool",
                f"Invoking tool '{a['tools'][0]}'…", 1.4)
            if i == 1:
                add(a["name"], "warn",
                    "Rate limit hit (429). Backing off 2.0s…", 2.0)
                add(a["name"], "success", "Retry succeeded. Continuing.",
                    2.1)
        if i < len(keys):
            add(a["name"], "success",
                f"Wrote memory['{keys[i]}'] → handoff complete", 0.7)
    add("Decision", "info",
        "Evaluating: priority >= threshold …", 0.5)
    add("Decision", "success", "Condition TRUE → routing to dispatcher",
        0.4)
    if agents:
        add(agents[-1]["name"], "success",
            "Action delivered successfully", 1.1)
    add("System", "success",
        f"Run complete ✓  {len(agents)} agents, 0 errors, "
        f"{t:.1f}s elapsed", 0.3)
    return log
