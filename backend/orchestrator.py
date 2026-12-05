from __future__ import annotations
import asyncio
import json
import logging
import os
import re
import time
from typing import Any, Callable
import urllib.request
import exporter
import mock_engine as mock
from prompts import CODEGEN, PLANNER, REFINE_PLAN
import sandbox
from validator import validate_code, validate_plan

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

log = logging.getLogger(__name__)


def detect_provider() -> str | None:
    for env_key, name in (
        ("GEMINI_API_KEY", "gemini"),
        ("GROQ_API_KEY", "groq"),
        ("ANTHROPIC_API_KEY", "anthropic"),
        ("OPENAI_API_KEY", "openai"),
    ):
        if os.getenv(env_key):
            return name
    return None


PROVIDER = detect_provider()


def _strip(t: str | None) -> str:
    if t is None:
        raise ValueError("LLM returned empty content (None)")
    t = re.sub(r"^```(?:json|python)?\s*", "", t.strip())
    if t.endswith("```"):
        t = t[:-3]
    return t.strip()


def _openai_compat(client: Any, model: str, system: str, user: str, json_mode: bool) -> str:
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.4,
        "max_tokens": 8000,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content


def resolve_provider(override: str | None = None) -> str | None:
    if override == "mock":
        return None
    if override in ("gemini", "groq", "anthropic", "openai", "ollama"):
        return override
    return detect_provider()


def _est_tokens(text: str) -> int:
    return max(1, len(text) // 4) if text else 0


def _llm(
    system: str,
    user: str,
    json_mode: bool = False,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
) -> str:
    prov = resolve_provider(provider)
    if prov == "gemini":
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=api_key or os.getenv("GEMINI_API_KEY"))
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            temperature=0.4,
            max_output_tokens=8000,
            response_mime_type="application/json" if json_mode else None,
        )
        resp = client.models.generate_content(
            model=model or os.getenv("MODEL", "gemini-2.5-flash"),
            contents=user,
            config=cfg,
        )
        return resp.text

    if prov == "anthropic":
        from anthropic import Anthropic
        c = Anthropic(api_key=api_key or os.getenv("ANTHROPIC_API_KEY"))
        r = c.messages.create(
            model=model or os.getenv("MODEL", "claude-3-5-sonnet-latest"),
            max_tokens=8000,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return r.content[0].text

    if prov == "groq":
        from groq import Groq
        return _openai_compat(
            Groq(api_key=api_key or os.getenv("GROQ_API_KEY")),
            model or os.getenv("MODEL", "llama-3.3-70b-versatile"),
            system,
            user,
            json_mode,
        )

    if prov == "openai":
        from openai import OpenAI
        return _openai_compat(
            OpenAI(api_key=api_key or os.getenv("OPENAI_API_KEY")),
            model or os.getenv("MODEL", "gpt-4o"),
            system,
            user,
            json_mode,
        )

    if prov == "ollama":
        base = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        payload: dict[str, Any] = {
            "model": model or os.getenv("MODEL", "llama3.2"),
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            payload["format"] = "json"
        req = urllib.request.Request(
            f"{base}/api/chat",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())
        return data.get("message", {}).get("content", "")

    raise RuntimeError("no provider")


async def _run_stage_with_repair(
    stage: str,
    initial_input: str,
    llm_and_validate: Callable[[str], Any],
    fallback_fn: Callable[[], Any],
    mock_delay: float,
    provider: str | None,
    max_retries: int = 2,
):
    """Yield SSE repair/progress dicts; last yielded item has '_done': (val, meta)."""
    if not provider:
        await asyncio.sleep(mock_delay)
        yield {"_done": (fallback_fn(), {})}
        return

    prompt_in = initial_input
    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            val = await asyncio.to_thread(llm_and_validate, prompt_in)
            meta = {"repairs": attempt} if attempt > 0 else {}
            yield {"_done": (val, meta)}
            return
        except Exception as e:
            last_err = e
            if attempt < max_retries:
                yield {
                    "stage": stage,
                    "status": "repairing",
                    "attempt": attempt + 1,
                    "detail": f"{type(e).__name__}: {e}",
                }
                prompt_in = (
                    f"{initial_input}\n\n"
                    f"Previous attempt failed validation with: {type(e).__name__}: {e}\n"
                    f"Fix ONLY the reported error and return valid output matching the schema."
                )

    log.warning("[%s LLM ERROR] %s: %s", stage.upper(), type(last_err).__name__, last_err)
    yield {
        "_done": (
            fallback_fn(),
            {"fallback": True, "warning": f"{type(last_err).__name__}: {last_err}"},
        )
    }


def _validate_codegen(plan: dict, raw_code: str) -> str:
    code = _strip(raw_code)
    errs = validate_code(plan, code)
    if errs:
        raise ValueError("; ".join(errs))
    return code


async def _run_spec_stages(
    plan_input: str,
    plan_llm_fn: Callable[[str, str | None, str | None, str | None], dict],
    plan_fallback_fn: Callable[[], dict],
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
):
    prov = resolve_provider(provider)
    stage_stats: dict[str, dict[str, Any]] = {}

    yield {"stage": "plan", "status": "running", "data": None}
    t0 = time.perf_counter()
    plan, meta = None, {}
    async for item in _run_stage_with_repair(
        "plan",
        plan_input,
        lambda u: plan_llm_fn(u, prov, model, api_key),
        plan_fallback_fn,
        1.0,
        prov,
    ):
        if "_done" in item:
            plan, meta = item["_done"]
        else:
            yield item
    plan_ms = round((time.perf_counter() - t0) * 1000, 1)
    plan_toks = _est_tokens(plan_input) + _est_tokens(json.dumps(plan))
    stage_stats["plan"] = {"ms": plan_ms, "tokens": plan_toks}
    yield {"stage": "plan", "status": "complete", "data": plan, **meta}

    yield {"stage": "codegen", "status": "running", "data": None}
    t0 = time.perf_counter()
    code, meta = "", {}
    plan_json = json.dumps(plan)
    async for item in _run_stage_with_repair(
        "codegen",
        plan_json,
        lambda u: _validate_codegen(
            plan,
            _llm(CODEGEN, u, False, provider=prov, model=model, api_key=api_key),
        ),
        lambda: mock.generate_code(plan),
        0.8,
        prov,
    ):
        if "_done" in item:
            code, meta = item["_done"]
        else:
            yield item
    code_ms = round((time.perf_counter() - t0) * 1000, 1)
    code_toks = _est_tokens(plan_json) + _est_tokens(code)
    stage_stats["codegen"] = {"ms": code_ms, "tokens": code_toks}
    files = exporter.ui_files({**plan, "code": code})
    yield {"stage": "codegen", "status": "complete", "data": {"code": code, "files": files}, **meta}

    yield {"stage": "simlog", "status": "running", "data": None}
    t0 = time.perf_counter()
    sim_meta: dict[str, Any] = {}
    if not prov:
        await asyncio.sleep(0.4)
    try:
        sim = await asyncio.to_thread(sandbox.run_dry_run, plan, code)
    except Exception as e:
        log.warning("[SANDBOX ERROR] %s: %s", type(e).__name__, e)
        sim = mock.generate_simulation(plan)
        sim_meta = {"fallback": True, "warning": f"{type(e).__name__}: {e}"}
    sim_ms = round((time.perf_counter() - t0) * 1000, 1)
    stage_stats["simlog"] = {"ms": sim_ms, "tokens": 0}
    yield {"stage": "simlog", "status": "complete", "data": {"simulation": sim}, **sim_meta}

    total_ms = round(sum(s["ms"] for s in stage_stats.values()), 1)
    total_tokens = sum(s["tokens"] for s in stage_stats.values())
    est_cost = 0.0 if prov in (None, "ollama") else round(total_tokens * 0.000001, 6)
    telemetry = {
        "provider": prov or "offline-mock",
        "model": model or ("mock" if not prov else os.getenv("MODEL", "default")),
        "stages": stage_stats,
        "total_ms": total_ms,
        "total_tokens": total_tokens,
        "est_cost_usd": est_cost,
    }
    yield {"stage": "done", "status": "complete", "data": {"telemetry": telemetry}}


async def run_pipeline(
    prompt: str,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
):
    """Yields stage events for a fresh multi-agent generation."""
    async for ev in _run_spec_stages(
        prompt,
        lambda u, p, m, k: validate_plan(
            json.loads(_strip(_llm(PLANNER, u, True, provider=p, model=m, api_key=k)))
        ),
        lambda: mock.generate_spec(prompt),
        provider=provider,
        model=model,
        api_key=api_key,
    ):
        yield ev


async def run_refine_pipeline(
    current_spec: dict,
    instruction: str,
    provider: str | None = None,
    model: str | None = None,
    api_key: str | None = None,
):
    """Yields stage events for an iterative spec refinement."""
    base_plan = {
        k: current_spec[k]
        for k in ("analysis", "agents", "tools", "workflow", "memory")
        if k in current_spec
    }
    refine_input = json.dumps({"spec": base_plan, "instruction": instruction})
    async for ev in _run_spec_stages(
        refine_input,
        lambda u, p, m, k: validate_plan(
            json.loads(_strip(_llm(REFINE_PLAN, u, True, provider=p, model=m, api_key=k)))
        ),
        lambda: validate_plan(mock.refine_spec(base_plan, instruction)),
        provider=provider,
        model=model,
        api_key=api_key,
    ):
        yield ev
