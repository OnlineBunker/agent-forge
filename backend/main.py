"""Agent Forge backend — FastAPI. Two real endpoints + examples."""
from __future__ import annotations
import io, json, uuid, zipfile
from fastapi import FastAPI
from fastapi.responses import StreamingResponse, JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from orchestrator import run_pipeline, PROVIDER

app = FastAPI(title="Agent Forge")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

MEMORY: dict[str, dict] = {}

EXAMPLES = [
    "Build an AI agent that summarizes GitHub issues and sends Slack "
    "alerts for high-priority bugs.",
    "Create an agent that monitors competitor pricing and emails me a "
    "weekly report.",
    "Build a research agent that searches the web, summarizes findings, "
    "and stores them in a database.",
    "Make an agent that triages customer support tickets by sentiment "
    "and routes urgent ones to a human.",
]


class GenReq(BaseModel):
    prompt: str


@app.get("/api/health")
def health():
    return {"ok": True, "mode": PROVIDER or "demo (offline mock)"}


@app.get("/api/examples")
def examples():
    return {"examples": EXAMPLES}


@app.post("/api/generate")
async def generate(req: GenReq):
    sid = str(uuid.uuid4())

    async def stream():
        spec: dict = {"id": sid, "prompt": req.prompt}
        async for ev in run_pipeline(req.prompt):
            d = ev.get("data")
            if isinstance(d, dict):
                spec.update(d)
            ev_out = dict(ev)
            ev_out["id"] = sid
            yield f"data: {json.dumps(ev_out)}\n\n"
        MEMORY[sid] = spec
        yield f"data: {json.dumps({'stage': 'stored', 'id': sid})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/api/spec/{sid}")
def get_spec(sid: str):
    if sid not in MEMORY:
        return JSONResponse({"error": "not found"}, status_code=404)
    return MEMORY[sid]


@app.get("/api/export/{sid}")
def export(sid: str, format: str = "zip"):
    spec = MEMORY.get(sid)
    if not spec:
        return JSONResponse({"error": "not found"}, status_code=404)

    if format == "json":
        return Response(
            json.dumps(spec, indent=2),
            media_type="application/json",
            headers={"Content-Disposition":
                     f'attachment; filename="agent_system_{sid[:8]}.json"'})

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("agent.py", spec.get("code", "# no code generated"))
        z.writestr("spec.json", json.dumps(spec, indent=2))
        z.writestr("requirements.txt", "langgraph\n")
        z.writestr("README.md",
                   f"# Generated Agent System\n\n**Prompt:** "
                   f"{spec.get('prompt','')}\n\n"
                   f"Run with: `pip install -r requirements.txt && "
                   f"python agent.py`\n")
    buf.seek(0)
    return Response(
        buf.read(), media_type="application/zip",
        headers={"Content-Disposition":
                 f'attachment; filename="agent_system_{sid[:8]}.zip"'})
