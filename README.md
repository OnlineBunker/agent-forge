<div align="center">

# Agent Forge

### *The multi-agent systems compiler — from plain English to verified, sandbox-tested, multi-framework code.*

[![CI](https://github.com/OnlineBunker/agent-forge/actions/workflows/ci.yml/badge.svg)](https://github.com/OnlineBunker/agent-forge/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE-009688?logo=fastapi&logoColor=white)
![Next.js 14](https://img.shields.io/badge/Next.js-14-000000?logo=nextdotjs&logoColor=white)
![Targets](https://img.shields.io/badge/Targets-LangGraph%20%7C%20CrewAI%20%7C%20OpenAI%20Agents%20%7C%20Google%20ADK-F97316)
![Isomorphism](https://img.shields.io/badge/AST%20Isomorphism-100%25%20(30%2F30)-10B981)

Describe any workflow in plain English and watch **Agent Forge** architect a validated multi-agent graph, self-repair invalid outputs, compile to **4 agent frameworks**, execute a real isolated dry-run with live state diffs, and export a **9-file runnable project with `pytest` smoke tests** — all streamed live over Server-Sent Events.

<br/>

<img src="docs/demo-build.png" alt="Agent Forge 4-pane builder showing Dagre workflow graph, multi-file syntax-highlighted code, sandboxed dry-run with state diffs, and iterative refinement" width="100%" />

</div>

---

## Why This Isn't Another Prompt Wrapper

Most LLM agent demos ask a model for code and hope it runs. **Agent Forge** treats natural language as the input to a **verified compiler pipeline**:

| Capability | How It Works | Module |
| :--- | :--- | :--- |
| **Compiler-in-the-Loop Self-Repair** | Validates every `PLAN` with Pydantic v2 + BFS graph reachability (no orphans, valid `agentId`/`writtenBy`, `>= 2` branches per `decision`) and every `CODEGEN` with `ast.parse()` + graph-isomorphism checks. Failures trigger up to 2 targeted repair retries streamed live via SSE. | [`validator.py`](backend/validator.py), [`orchestrator.py`](backend/orchestrator.py) |
| **Isolated Sandboxed Dry-Run** | Replaces fake "simulated logs" with real execution in a `python -I` subprocess (`PATH=""`, 5s timeout, 25-step loop guard) using a `StateGraph` shim, streaming actual step timings and per-node `Δ` state diffs. | [`sandbox.py`](backend/sandbox.py) |
| **4-Target Compiler Backend** | Treats `spec.json` as a framework-agnostic Intermediate Representation (IR) and compiles to **LangGraph**, **CrewAI**, **OpenAI Agents SDK**, or **Google ADK** on demand. | [`compilers.py`](backend/compilers.py) |
| **Iterative Graph Refinement** | Follow-up prompt bar (`POST /api/refine/{sid}`) patches the active system (e.g. *"Add a human approval gate"*), re-verifies invariants, forks a linked child spec, and updates the live graph & code. | [`main.py`](backend/main.py), [`mock_engine.py`](backend/mock_engine.py) |
| **Runnable 9-File `.zip` Export** | Ships `agent.py`, `tools.py` (stdlib adapters + `TOOL_REGISTRY`), `state.py`, `tests/test_workflow.py` (`pytest` smoke test), `.env.example`, `requirements.txt`, `Dockerfile`, `spec.json`, and `README.md`. | [`exporter.py`](backend/exporter.py), [`tools_registry.py`](backend/tools_registry.py) |
| **SQLite Persistence & BYOK/Ollama** | Persists runs in SQLite (`agent_forge.db`) with `/build?id=<sid>` deep-links, run history, per-stage latency/token/cost telemetry, session-only BYOK keys (never persisted), and local Ollama support. | [`store.py`](backend/store.py), [`orchestrator.py`](backend/orchestrator.py) |

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js 14 + React Flow (Dagre)"] -->|SSE / REST| API["FastAPI (main.py)"]
    API --> ORCH["Orchestrator (orchestrator.py)"]
    ORCH -->|1. PLAN + Repair Loop| VAL["Pydantic + BFS Validator (validator.py)"]
    ORCH -->|2. CODEGEN + Repair Loop| AST["AST + Isomorphism Verifier"]
    ORCH -->|3. DRY-RUN| SBX["Isolated python -I Sandbox (sandbox.py)"]
    ORCH -->|Compile Target| CMP["LangGraph / CrewAI / OpenAI Agents / Google ADK"]
    API --> DB[("SQLite (store.py)")]
```

---

## Verified Benchmarks

Evaluated across **30 multi-domain prompts** (`eval/prompts.json` spanning DevOps, Research/RAG, Support Triage, Data/ETL, Finance, and Human-in-the-Loop approvals) comparing the original v1 prototype against the verified compiler pipeline:

| Metric | Phase 0 (`v1` Baseline) | Verified Pipeline (`final`, `offline-mock`) |
| :--- | :---: | :---: |
| **Schema Conformance** | 100.0% | **100.0%** |
| **Graph Structural Integrity** | 100.0% | **100.0%** |
| **AST Compile Rate** | 100.0% | **100.0%** |
| **Spec-to-Code Isomorphism** *(decisions wired via `add_conditional_edges`)* | 0.0% | **100.0%** |
| **Trace Grounding** | 100.0% | **100.0%** |
| **Latency p50 / p95** | 0.02 ms / 0.04 ms | 68.42 ms / 128.36 ms *(includes real `python -I` subprocess dry-run)* |

Reproduce locally:

```bash
backend/.venv/bin/python -m eval.run --mode mock
# Or against a configured LLM provider:
backend/.venv/bin/python -m eval.run --mode live --label live
```

Full per-prompt records and methodology live in [`BENCHMARKS.md`](BENCHMARKS.md) and [`eval/`](eval/).

---

## 60-Second Quickstart

Runs **fully offline** out of the box with zero API keys required.

### Option 1 — One-Shot Launcher (macOS / Linux)

```bash
git clone https://github.com/OnlineBunker/agent-forge.git && cd agent-forge
./run.sh
# Backend → http://localhost:8000  ·  Frontend → http://localhost:3000
```

### Option 2 — Manual Setup (Backend + Frontend)

```bash
# 1. Backend (Python 3.12 recommended)
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# 2. Frontend (new terminal)
cd frontend
npm install && npm run dev
```

### Option 3 — Docker (Backend)

```bash
cd backend
docker build -t agent-forge-backend .
docker run --rm -p 8000:8000 agent-forge-backend
```

---

## LLM Providers, BYOK & Local Ollama

Set a key in `backend/.env`, pass a **session-only BYOK key** directly in the UI (never logged or stored in SQLite), or pick `ollama` / `mock`:

| Provider | Env Var | Default Model | Notes |
| :--- | :--- | :--- | :--- |
| **Mock Engine** | *(none)* | `mock` | Deterministic offline demo mode |
| **Google Gemini** | `GEMINI_API_KEY` | `gemini-2.5-flash` | Native `google-genai` SDK + JSON mode |
| **Groq** | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | Fast inference + JSON object mode |
| **Anthropic** | `ANTHROPIC_API_KEY` | `claude-3-5-sonnet-latest` | Native Anthropic SDK |
| **OpenAI** | `OPENAI_API_KEY` | `gpt-4o` | JSON object mode |
| **Ollama (Local)** | `OLLAMA_BASE_URL` | `llama3.2` | Zero-dependency HTTP to `localhost:11434` |

---

## Tests & CI

Every pull request and push to `main` runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

```bash
# Backend unit, validator, self-repair, sandbox, compiler, & zip-export smoke tests
cd backend && .venv/bin/pytest -v

# 30-prompt evaluation suite
python -m eval.run --mode mock

# Frontend typecheck & production build
cd frontend && npx tsc --noEmit && npm run build
```

---

## API Reference

| Method | Endpoint | Returns | Description |
| ---: | :--- | :--- | :--- |
| `GET` | `/api/health` | JSON | Active mode + supported providers |
| `GET` | `/api/examples` | JSON | Starter prompt suggestions |
| `POST` | `/api/generate` | SSE | Stream `plan` → `codegen` → `simlog` (dry-run) → `done` (`telemetry`) → `stored` |
| `POST` | `/api/refine/{sid}` | SSE | Iteratively patch an existing spec and fork a linked child run |
| `GET` | `/api/specs` | JSON | List recent saved runs (`?limit=20`) |
| `GET` | `/api/spec/{sid}` | JSON | Retrieve a stored spec for `/build?id=<sid>` deep-links |
| `GET` | `/api/compile/{sid}?target=` | JSON | Re-compile spec to `langgraph`, `crewai`, `openai_agents`, or `google_adk` |
| `GET` | `/api/export/{sid}?format=&target=` | `zip \| json` | Download the 9-file runnable project zip for `target`, or raw JSON |

<details>
<summary><strong>SSE Event Contract & Pipeline Stages</strong></summary>

```jsonc
{ "stage": "plan",    "status": "running",   "data": null, "id": "..." }
{ "stage": "plan",    "status": "repairing", "attempt": 1, "detail": "...", "id": "..." }
{ "stage": "plan",    "status": "complete",  "data": { /* validated spec */ }, "id": "..." }
{ "stage": "codegen", "status": "running",   "data": null, "id": "..." }
{ "stage": "codegen", "status": "complete",  "data": { "code": "...", "files": { /* 4 tabs */ } }, "id": "..." }
{ "stage": "simlog",  "status": "running",   "data": null, "id": "..." }
{ "stage": "simlog",  "status": "complete",  "data": { "simulation": [/* dry-run + state_diff */] }, "id": "..." }
{ "stage": "done",    "status": "complete",  "data": { "telemetry": { /* ms, tokens, est_cost_usd */ } }, "id": "..." }
{ "stage": "stored",  "id": "..." }
```

1. **PLAN (+ Self-Repair):** Generates `analysis`, `agents`, `tools`, `workflow`, and `memory`, then validates invariants via `PlanSpec`.
2. **CODEGEN (+ Self-Repair):** Generates `agent.py` with `AgentState` and `add_conditional_edges`, validates AST + isomorphism, and builds multi-file UI tabs (`agent.py`, `tools.py`, `state.py`, `tests/test_workflow.py`).
3. **DRY-RUN (`simlog`):** Executes `agent.py` in `sandbox.py` (`python -I`, isolated env, 5s timeout) and captures real `state_diff` (`Δ`) transitions.

</details>

<details>
<summary><strong>Exported 9-File Project Structure & Usage</strong></summary>

```text
agent_system_<id>_<target>.zip
├── agent.py                # Compiled entrypoint (LangGraph / CrewAI / OpenAI Agents / Google ADK)
├── tools.py                # Runnable stdlib tool adapters + TOOL_REGISTRY
├── state.py                # TypedDict AgentState matching memory.schema
├── tests/test_workflow.py  # Pytest smoke test (AST + tools + graph execution)
├── .env.example            # Required env vars inferred from selected tools
├── requirements.txt        # Target framework + pytest + python-dotenv
├── Dockerfile              # python:3.12-slim container image
├── spec.json               # Full validated intermediate representation
└── README.md               # Target-specific quickstart
```

Run the exported project immediately:

```bash
unzip agent_system_<id>_langgraph.zip -d my_agent && cd my_agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -v
python agent.py
```

</details>

<details>
<summary><strong>Repository Layout & Troubleshooting</strong></summary>

```text
agent-forge/
├── backend/
│   ├── main.py              # FastAPI app, SSE endpoints, export & compile routes
│   ├── orchestrator.py      # Self-healing pipeline, BYOK/Ollama dispatch, telemetry
│   ├── validator.py         # Pydantic v2 schema, BFS graph invariants, AST verifier
│   ├── sandbox.py           # Isolated python -I StateGraph dry-run + state diffs
│   ├── compilers.py         # Multi-framework compiler (LangGraph, CrewAI, OpenAI, ADK)
│   ├── tools_registry.py    # Runnable stdlib tool adapters
│   ├── exporter.py          # 9-file project scaffold & zip builder
│   ├── store.py             # SQLite persistence (specs, history)
│   ├── mock_engine.py       # Offline generator & spec refiner
│   ├── prompts.py           # System prompts for PLAN / CODEGEN / REFINE_PLAN
│   └── tests/test_core.py   # Unit, sandbox, compiler, & FastAPI contract tests
├── eval/
│   ├── prompts.json         # 30-prompt multi-domain benchmark dataset
│   └── run.py               # Evaluation harness (writes BENCHMARKS.md)
├── frontend/
│   ├── app/page.tsx         # Hero prompt input, provider/BYOK picker, recent runs
│   ├── app/build/page.tsx   # 4-pane builder, refine chat, target switcher, history
│   └── components/          # Dagre WorkflowGraph, tabbed CodePanel, dry-run Terminal
├── docs/demo-build.png      # Live UI screenshot
└── .github/workflows/ci.yml # GitHub Actions CI
```

- **Frontend says "Backend unreachable":** Ensure uvicorn is listening on `:8000` (Next.js rewrites `/api/*` → `http://localhost:8000`, or override `NEXT_PUBLIC_API`).
- **`/api/health` shows `"demo (offline mock)"` after editing `.env`:** Restart uvicorn so `python-dotenv` reloads environment variables.
- **Stage shows a fallback warning:** Check uvicorn logs for `[PLAN LLM ERROR]` / `[CODEGEN LLM ERROR]` or switch provider/model directly in the UI.

</details>
