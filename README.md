# 🔥 Agent Forge — the agent that builds agents

Type a plain-English request → watch a multi-agent system design itself live:
task analysis, agent roles, an animated workflow graph, tool selection,
memory schema, runnable code, and a simulated execution terminal.

**Runs 100% offline by default** (intelligent mock engine) so your demo can
never break. Add an API key only if you want real LLM output.

---

## ✅ Prerequisites
- Python 3.10+
- Node.js 18+

## ▶️ Run (two terminals)

### Terminal 1 — backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Terminal 2 — frontend
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000**

---

## 🤖 Optional: use a real LLM
By default it runs in **demo mode** (no key needed). To use a real model:
```bash
cd backend
cp .env.example .env
# put ANTHROPIC_API_KEY=... OR OPENAI_API_KEY=... in .env, then:
export $(cat .env | xargs)         # Windows: set them manually
uvicorn main:app --reload --port 8000
```
The pipeline auto-detects the key; if a call fails it silently falls back to
the mock engine, so the demo is always safe.

---

## 🎬 Best demo flow (90 seconds)
1. Land on the hero page, click the **GitHub issues** example chip.
2. Hit **Forge the system**.
3. Narrate as it streams: "It's analyzing the request… designing agents…"
4. Nodes pop into the graph one by one; agent cards stagger in.
5. Code types itself out; the terminal "runs" the agents (note the
   rate-limit warning + recovery — looks real).
6. Click **Export .zip** → open `agent.py` to show real runnable code.

## 🧱 Architecture
```
Next.js + Tailwind + React Flow  ──SSE──▶  FastAPI
                                            └─ 3-stage pipeline
                                               (LLM or mock):
                                               PLAN → CODEGEN → SIMLOG
```
No database, no auth, no infra. In-memory dict only. By design.
