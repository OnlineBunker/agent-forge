from __future__ import annotations
import json
import uuid
from fastapi import FastAPI
from fastapi.responses import StreamingResponse, JSONResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, field_validator
import compilers
import exporter
from orchestrator import PROVIDER, run_pipeline, run_refine_pipeline
import store

app = FastAPI(title="Agent Forge")
app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])
store.init_db()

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
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None

    @field_validator("prompt")
    @classmethod
    def prompt_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("prompt cannot be blank")
        return v


class RefineReq(BaseModel):
    instruction: str
    provider: str | None = None
    model: str | None = None
    api_key: str | None = None

    @field_validator("instruction")
    @classmethod
    def instruction_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("instruction cannot be blank")
        return v


def _sse_response(sid: str, prompt: str, events_iter, parent_id: str | None = None):
    async def stream():
        spec: dict = {"id": sid, "prompt": prompt}
        if parent_id:
            spec["parent_id"] = parent_id
        try:
            async for ev in events_iter:
                d = ev.get("data")
                if isinstance(d, dict):
                    spec.update(d)
                ev_out = dict(ev)
                ev_out["id"] = sid
                yield f"data: {json.dumps(ev_out)}\n\n"
            store.save_spec(sid, spec)
            yield f"data: {json.dumps({'stage': 'stored', 'id': sid})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'stage': 'error', 'status': 'error', 'id': sid, 'error': f'{type(e).__name__}: {e}'})}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "mode": PROVIDER or "demo (offline mock)",
        "providers": ["auto", "mock", "gemini", "groq", "anthropic", "openai", "ollama"],
    }


@app.get("/api/examples")
def examples():
    return {"examples": EXAMPLES}


@app.post("/api/generate")
async def generate(req: GenReq):
    sid = str(uuid.uuid4())
    return _sse_response(
        sid,
        req.prompt,
        run_pipeline(req.prompt, provider=req.provider, model=req.model, api_key=req.api_key),
    )


@app.post("/api/refine/{sid}")
async def refine(sid: str, req: RefineReq):
    current = store.get_spec(sid)
    if not current:
        return JSONResponse({"error": "not found"}, status_code=404)
    new_sid = str(uuid.uuid4())
    prompt = f"{current.get('prompt', '')} [Refined: {req.instruction}]".strip()
    return _sse_response(
        new_sid,
        prompt,
        run_refine_pipeline(
            current, req.instruction, provider=req.provider, model=req.model, api_key=req.api_key
        ),
        parent_id=sid,
    )


@app.get("/api/specs")
def list_specs(limit: int = 20):
    return {"specs": store.list_specs(limit=limit)}


@app.get("/api/spec/{sid}")
def get_spec(sid: str):
    spec = store.get_spec(sid)
    if not spec:
        return JSONResponse({"error": "not found"}, status_code=404)
    return spec


@app.get("/api/compile/{sid}")
def compile_target(sid: str, target: str = "langgraph"):
    spec = store.get_spec(sid)
    if not spec:
        return JSONResponse({"error": "not found"}, status_code=404)
    try:
        return {"id": sid, "target": target, "code": compilers.compile_spec(spec, target)}
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.get("/api/export/{sid}")
def export(sid: str, format: str = "zip", target: str = "langgraph"):
    spec = store.get_spec(sid)
    if not spec:
        return JSONResponse({"error": "not found"}, status_code=404)

    if format == "json":
        return Response(
            json.dumps(spec, indent=2),
            media_type="application/json",
            headers={"Content-Disposition":
                     f'attachment; filename="agent_system_{sid[:8]}.json"'})

    try:
        zip_bytes = exporter.build_project_zip(spec, target=target)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    return Response(
        zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition":
                 f'attachment; filename="agent_system_{sid[:8]}_{target}.zip"'})
