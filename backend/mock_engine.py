"""Heuristic offline generator. Produces a believable AgentSystemSpec for ANY
prompt without an API key — this is your demo-safety net. If a real LLM key is
configured, orchestrator.py uses the LLM instead and this is never called."""
from __future__ import annotations
import re

ICONS = ["github", "search", "brain", "bell", "database", "code", "mail",
         "filter", "chart", "shield", "api", "file"]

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
    state_keys = "\n".join(
        f"    {s['key']}: {_pytype(s['type'])}"
        for s in spec["memory"]["schema"])
    agent_fns = []
    for a in spec["agents"]:
        fn = a["id"]
        resp = " / ".join(a["responsibilities"])
        agent_fns.append(f'''def {fn}(state: AgentState) -> AgentState:
    """{a['name']} — {a['role']}.

    Responsibilities: {resp}
    """
    logging.info("[{a['name']}] running")
    # TODO: implement using tools: {a['tools'] or 'none'}
    return state''')
    fns = "\n\n\n".join(agent_fns)
    wiring = "\n".join(
        f'    g.add_node("{a["id"]}", {a["id"]})' for a in spec["agents"])
    entry = spec["agents"][0]["id"]
    chain = "\n".join(
        f'    g.add_edge("{spec["agents"][i]["id"]}", '
        f'"{spec["agents"][i+1]["id"]}")'
        for i in range(len(spec["agents"]) - 1))

    return f'''"""Auto-generated multi-agent system.
Generated by Agent Forge. LangGraph-style scaffold — fill in the TODOs.
"""
from __future__ import annotations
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
{wiring}
    g.set_entry_point("{entry}")
{chain}
    g.add_edge("{spec['agents'][-1]['id']}", END)
    return g.compile()


if __name__ == "__main__":
    app = build_graph()
    result = app.invoke({{}})
    logging.info("Final state: %s", result)
'''


def _pytype(t: str) -> str:
    return {"list": "List[Any]", "dict": "Dict[str, Any]",
            "str": "str", "int": "int"}.get(t, "Any")


def generate_simulation(spec: dict) -> list[dict]:
    agents = spec["agents"]
    keys = [s["key"] for s in spec["memory"]["schema"]]
    log = []
    t = 0.0

    def add(agent, level, msg, dt):
        nonlocal t
        t += dt
        log.append({"ts": f"{int(t//60):02d}:{t % 60:04.1f}",
                    "agent": agent, "level": level, "msg": msg})

    add("System", "info", "Booting multi-agent runtime…", 0.3)
    add("System", "info",
        f"Loaded {len(agents)} agents, {len(spec['tools'])} tools", 0.4)
    for i, a in enumerate(agents):
        add(a["name"], "info", f"Activated — {a['role'].lower()}", 0.6)
        if a["tools"]:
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
    add(agents[-1]["name"], "success",
        "Action delivered successfully", 1.1)
    add("System", "success",
        f"Run complete ✓  {len(agents)} agents, 0 errors, "
        f"{t:.1f}s elapsed", 0.3)
    return log
