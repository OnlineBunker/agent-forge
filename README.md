# Agent Forge — the agent that builds agents

Type a plain-English request and watch a multi-agent system design itself in
real time: validated architecture specs, agent roles, a Dagre-laid workflow
graph, runnable tool adapters, multi-framework Python scaffolding (**LangGraph**,
**CrewAI**, **OpenAI Agents**, **Google ADK**), iterative refinement, SQLite run
history, and an isolated sandboxed dry-run trace with live state diffs — all
streamed over Server-Sent Events.

Runs **fully offline** with the built-in mock engine when no LLM key is set.
Drop in a provider key (Groq / Gemini / Anthropic / OpenAI), pass a session-only
BYOK key in the UI, or point at local **Ollama**. Any LLM failure runs up to 2
self-repair retries before surfacing an explicit fallback warning.

---

## Table of contents

- [Architecture](#architecture)
- [Project layout](#project-layout)
- [Prerequisites](#prerequisites)
- [Running the backend — Option A: Docker](#running-the-backend--option-a-docker)
- [Running the backend — Option B: Python venv](#running-the-backend--option-b-python-venv)
- [Running the frontend](#running-the-frontend)
- [One-shot launcher (macOS / Linux)](#one-shot-launcher-macos--linux)
- [Configuring an LLM provider](#configuring-an-llm-provider)
- [Tech stack and libraries](#tech-stack-and-libraries)
- [API reference](#api-reference)
- [Pipeline stages](#pipeline-stages)
- [The generated zip — what to do with it](#the-generated-zip--what-to-do-with-it)
- [Troubleshooting](#troubleshooting)

---

## Architecture

```mermaid
flowchart LR
    UI["Next.js 14 + React Flow (Dagre)"] -->|SSE / REST| API["FastAPI (main.py)"]
    API --> ORCH["Orchestrator (orchestrator.py)"]
    ORCH -->|1. PLAN + Repair Loop| VAL["Pydantic + Graph Validator"]
    ORCH -->|2. CODEGEN + Repair Loop| AST["AST + Isomorphism Verifier"]
    ORCH -->|3. DRY-RUN| SBX["Isolated python -I Sandbox"]
    ORCH -->|Compile Target| CMP["LangGraph / CrewAI / OpenAI Agents / Google ADK"]
    API --> DB[("SQLite (store.py)")]
```

Specs persist in SQLite (`backend/agent_forge.db`), supporting `/build?id=<sid>` deep-links, run history, and iterative refinement via `POST /api/refine/{sid}`.

---

## Project layout

```
agent-forge/
├── backend/
│   ├── main.py              FastAPI app, SSE endpoints, export & compile routes
│   ├── orchestrator.py      Self-healing pipeline, BYOK/Ollama dispatch, telemetry
│   ├── validator.py         Pydantic v2 schema, BFS graph invariants, AST verifier
│   ├── sandbox.py           Isolated python -I StateGraph dry-run + state diffs
│   ├── compilers.py         Multi-framework compiler (LangGraph, CrewAI, OpenAI, ADK)
│   ├── tools_registry.py    Runnable stdlib tool adapters
│   ├── exporter.py          9-file project scaffold & zip builder
│   ├── store.py             SQLite persistence (specs, history)
│   ├── mock_engine.py       Offline generator & spec refiner
│   ├── prompts.py           System prompts for PLAN / CODEGEN / REFINE_PLAN
│   └── tests/test_core.py   Unit, sandbox, compiler, & FastAPI contract tests
├── eval/
│   ├── prompts.json         30-prompt multi-domain benchmark dataset
│   └── run.py               Evaluation harness (writes BENCHMARKS.md)
├── frontend/
│   ├── app/page.tsx         Hero prompt input, provider/BYOK picker, recent runs
│   ├── app/build/page.tsx   4-pane builder, refine chat, target switcher, history
│   └── components/          Dagre WorkflowGraph, tabbed CodePanel, dry-run Terminal
└── .github/workflows/ci.yml GitHub Actions CI (pytest, eval, tsc, next build)
```

---

## Prerequisites

| Component | Version |
|-----------|---------|
| Python    | 3.10 or newer (image uses 3.11) |
| Node.js   | 18 or newer |
| Docker    | Optional — only for the containerised backend |

No system services (Postgres, Redis, etc.) are required.

---

## Running the backend — Option A: Docker

The provided `Dockerfile` builds a self-contained image. From the repository
root:

```bash
cd backend

# 1. Build the image
docker build -t agent-forge-backend .

# 2. Run it
docker run --rm -p 8000:8000 \
  --env-file .env \                    # optional — only if you have a key
  --name agent-forge-backend \
  agent-forge-backend
```

The container exposes port 8000 and starts uvicorn with
`--host 0.0.0.0 --proxy-headers`. To skip the env file and run purely in mock
mode, drop the `--env-file` flag.

Pass env vars inline if you prefer:

```bash
docker run --rm -p 8000:8000 \
  -e GROQ_API_KEY=gsk_... \
  -e MODEL=llama-3.3-70b-versatile \
  agent-forge-backend
```

Sanity check:

```bash
curl http://localhost:8000/api/health
# → {"ok":true,"mode":"groq"}    (or "demo (offline mock)")
```

### docker compose (optional)

If you'd rather not type long `docker run` lines, drop this into
`backend/docker-compose.yml`:

```yaml
services:
  backend:
    build: .
    ports:
      - "8000:8000"
    env_file:
      - .env
    restart: unless-stopped
```

Then `docker compose up --build` from `backend/`.

---

## Running the backend — Option B: Python venv

This is the path used during local development. Hot-reloads on file changes.

```bash
cd backend

# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# 3. (Optional) copy the env template and add a key
cp .env.example .env
# edit .env to add ONE of GROQ_API_KEY / GEMINI_API_KEY / ANTHROPIC_API_KEY / OPENAI_API_KEY

# 4. Run with auto-reload
uvicorn main:app --reload --port 8000
```

On startup you should see:

```
[orchestrator] python=/.../backend/.venv/bin/python
[orchestrator] PROVIDER=groq MODEL=(default)
INFO:     Uvicorn running on http://127.0.0.1:8000
```

If `PROVIDER=None`, no key was detected — that's fine, the mock engine handles
everything.

> **Heads-up.** `python-dotenv` loads `.env` once at import time. After
> editing the file, restart uvicorn (Ctrl+C → `uvicorn main:app --reload`).
> `--reload` watches Python files, not `.env`.

---

## Running the frontend

The frontend is independent of how the backend is started, as long as the
backend is reachable on port 8000 (or whatever you set in `NEXT_PUBLIC_API`).

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>.

`frontend/next.config.js` proxies `/api/*` to `http://localhost:8000` by
default. To point it elsewhere (e.g. a deployed backend), export
`NEXT_PUBLIC_API` before `npm run dev`:

```bash
NEXT_PUBLIC_API=https://my-backend.example.com npm run dev
```

Production build:

```bash
npm run build
npm run start                          # serves the prebuilt app
```

---

## One-shot launcher (macOS / Linux)

For convenience, `run.sh` starts both processes:

```bash
./run.sh
# Backend on :8000  ·  Frontend on :3000  ·  Ctrl+C to stop both
```

It creates the venv if missing, installs Python deps, runs `npm install`, and
launches both servers in the background. Not suitable for production.

---

## Configuring an LLM provider

The orchestrator auto-detects exactly one provider, with this priority:

```
GEMINI_API_KEY  →  GROQ_API_KEY  →  ANTHROPIC_API_KEY  →  OPENAI_API_KEY
```

Set **one** in `backend/.env`:

```env
# Pick ONE block:

# --- Groq (free tier, very fast) ---
GROQ_API_KEY=gsk_...
MODEL=llama-3.3-70b-versatile          # default; also: openai/gpt-oss-120b, etc.

# --- Google Gemini ---
# GEMINI_API_KEY=AIza...
# MODEL=gemini-2.5-flash

# --- Anthropic Claude ---
# ANTHROPIC_API_KEY=sk-ant-...
# MODEL=claude-3-5-sonnet-latest

# --- OpenAI ---
# OPENAI_API_KEY=sk-...
# MODEL=gpt-4o
```

If a real provider call fails for any reason (rate limit, 5xx, malformed
JSON, missing key), the orchestrator silently falls back to the mock engine
for that stage. The pipeline always completes.

---

## Tech stack and libraries

### Backend (`backend/requirements.txt`)

| Library         | Version  | Why it's here |
|-----------------|----------|----------------|
| `fastapi`       | 0.115.0  | HTTP framework, SSE streaming, Pydantic request validation |
| `uvicorn[standard]` | 0.30.6 | ASGI server with `--reload`, websockets, http-tools |
| `pydantic`      | 2.9.2    | Request/response models (`GenReq`) |
| `python-dotenv` | 1.0.1    | Loads `backend/.env` on import |
| `anthropic`     | 0.39.0   | Native Claude SDK (used only if `ANTHROPIC_API_KEY` is set) |
| `openai`        | 1.55.0   | Native OpenAI SDK (used only if `OPENAI_API_KEY` is set) |
| `google-genai`  | latest   | Google's native Gemini SDK (avoids `httpx` proxies incompat) |
| `groq`          | latest   | Native Groq SDK (used only if `GROQ_API_KEY` is set) |

Each provider's library is imported lazily — only the active provider's
package is touched at runtime, so an outage in one SDK can't crash startup.

### Frontend (`frontend/package.json`)

| Package           | Version  | Why |
|-------------------|----------|-----|
| `next`            | 14.2.5   | App-router framework, dev rewrites for `/api/*` |
| `react`           | 18.3.1   | UI runtime |
| `react-dom`       | 18.3.1   | DOM renderer |
| `reactflow`       | 11.11.4  | Workflow graph with custom nodes |
| `lucide-react`    | 0.395.0  | Icon set (Bot, GitBranch, Github, …) |
| `typescript`      | 5.5.3    | Type-safe components |
| `tailwindcss`     | 3.4.4    | Utility CSS — see `tailwind.config.ts` for the forge palette |
| `postcss`         | 8.4.39   | CSS processing pipeline |
| `autoprefixer`    | 10.4.19  | Vendor prefixes |
| `@types/react`    | 18.3.3   | React types |
| `@types/node`     | 20.14.9  | Node types |

Fonts (loaded via Google Fonts in `layout.tsx`):

- **Bricolage Grotesque** — display headings
- **JetBrains Mono** — body, code, terminal

---

## API reference

All endpoints are CORS-open (`*`) and live under `/api/`:

| Method | Path | Returns | Notes |
|-------:|------|---------|-------|
| GET    | `/api/health` | JSON | `{ok, mode, providers}` |
| GET    | `/api/examples` | JSON | List of 4 starter prompts |
| POST   | `/api/generate` | SSE | Body: `{prompt, provider?, model?, api_key?}` (`api_key` is never stored) |
| POST   | `/api/refine/{sid}` | SSE | Body: `{instruction, provider?, model?, api_key?}` — forks & updates spec |
| GET    | `/api/specs` | JSON | Recent saved runs (`?limit=20`) |
| GET    | `/api/spec/{sid}` | JSON | Full spec for a finished run; 404 if id unknown |
| GET    | `/api/compile/{sid}?target=` | JSON | Compile spec to `langgraph`, `crewai`, `openai_agents`, or `google_adk` |
| GET    | `/api/export/{sid}?format=&target=` | zip\|json | 9-file runnable project zip for selected `target`, or raw JSON |

### Tests & Benchmarks

```bash
cd backend && .venv/bin/pytest -v
python -m eval.run --mode mock
```

See [BENCHMARKS.md](BENCHMARKS.md) for Phase 0 → verified benchmark metrics.

### SSE event shape

```jsonc
{ "stage": "plan",    "status": "running",   "data": null, "id": "..." }
{ "stage": "plan",    "status": "repairing", "attempt": 1, "detail": "...", "id": "..." }
{ "stage": "plan",    "status": "complete",  "data": { /* validated spec */ }, "id": "..." }
{ "stage": "codegen", "status": "running",   "data": null, "id": "..." }
{ "stage": "codegen", "status": "complete",  "data": { "code": "...", "files": { /* 4 tabs */ } }, "id": "..." }
{ "stage": "simlog",  "status": "running",   "data": null, "id": "..." }
{ "stage": "simlog",  "status": "complete",  "data": { "simulation": [/* dry-run + state_diff */] }, "id": "..." }
{ "stage": "done",    "status": "complete",  "data": { "telemetry": { /* ms, tokens, cost */ } }, "id": "..." }
{ "stage": "stored",  "id": "..." }
```

---

## Pipeline stages

The orchestrator (`backend/orchestrator.py`) runs three verified stages in sequence:

1. **PLAN (+ Self-Repair)** — designs the JSON spec (`analysis`, `agents`, `tools`, `workflow`, `memory`) and validates it with Pydantic v2 + BFS graph invariants in `backend/validator.py`. Invalid LLM outputs trigger up to 2 targeted repair retries (`status: "repairing"`) before falling back with a warning.
2. **CODEGEN (+ Self-Repair)** — generates `agent.py` (with `AgentState`, agent functions, and `add_conditional_edges` for every `decision` node) and verifies AST compilation + spec-to-code graph isomorphism (`validate_code`), emitting `files` (`agent.py`, `tools.py`, `state.py`, `tests/test_workflow.py`).
3. **DRY-RUN (`simlog`)** — executes the generated `agent.py` inside an isolated `python -I` subprocess (`backend/sandbox.py`, `PATH=""`, 5s timeout, 25-step loop guard) with a `StateGraph` shim, streaming real step timings and per-node `state_diff` entries.

---

## The generated zip — what to do with it

The exported `.zip` (`/api/export/{sid}?target=langgraph|crewai|openai_agents|google_adk`) contains a runnable 9-file project:

```
agent.py                Compiled multi-agent entrypoint for the selected framework
tools.py                Runnable stdlib tool adapters + TOOL_REGISTRY
state.py                TypedDict AgentState matching memory.schema
tests/test_workflow.py  Pytest smoke test (verifies AST, tools, and graph execution)
.env.example            Required environment variables for selected tools
requirements.txt        Target framework + pytest + python-dotenv
Dockerfile              python:3.12-slim container image
spec.json               Full validated intermediate representation
README.md               Target-specific quickstart
```

To run and test locally:

```bash
unzip agent_system_<id>_langgraph.zip -d my_agent && cd my_agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -v
python agent.py
```

`tools.py` ships with working dry-run fallbacks out of the box and switches to live API calls as soon as you populate `.env` (e.g. `GITHUB_TOKEN`, `SLACK_WEBHOOK_URL`, `SMTP_HOST`, `OPENAI_API_KEY`).

---

## Troubleshooting

**Build page is stuck on "Awaiting architecture…" forever.**
Open the network tab and confirm `/api/generate` is streaming. If the first
event arrives but nothing follows, the LLM provider is likely retrying
internally — check the uvicorn log for `[PLAN LLM ERROR]` /
`[CODEGEN LLM ERROR]` lines (Gemini 503s during peak hours are common). Swap
to Groq or `gemini-1.5-flash`, or comment the key out to use the mock.

**`/api/health` returns `mode: "demo (offline mock)"` even though I set a key.**
Restart uvicorn after editing `.env` — `python-dotenv` only reads it at
import.

**The code panel cuts off mid-function.**
The codegen response hit `max_tokens`. Bump the value in
`backend/orchestrator.py` (currently 8000 across providers; Groq allows up to
~32k for `llama-3.3-70b-versatile`).

**`docker build` fails compiling a wheel.**
The image installs `build-essential gcc libffi-dev libssl-dev` for exactly
this case. If something newer than what's pinned still fails, rebuild with
`--no-cache`.

**Frontend says "Backend unreachable".**
The Next.js rewrite in `next.config.js` proxies `/api/*` to
`http://localhost:8000`. Make sure the backend is listening there, or set
`NEXT_PUBLIC_API` before `npm run dev`.
