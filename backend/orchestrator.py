from __future__ import annotations
import os, json, asyncio
import mock_engine as mock
from prompts import PLANNER, CODEGEN, SIMLOG

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PROVIDER = None
if os.getenv("GEMINI_API_KEY"):
    PROVIDER = "gemini"
elif os.getenv("GROQ_API_KEY"):
    PROVIDER = "groq"
elif os.getenv("ANTHROPIC_API_KEY"):
    PROVIDER = "anthropic"
elif os.getenv("OPENAI_API_KEY"):
    PROVIDER = "openai"


def _strip(t: str) -> str:
    if t is None:
        raise ValueError("LLM returned empty content (None)")
    t = t.strip()
    for fence in ("```json", "```python", "```"):
        if t.startswith(fence):
            t = t[len(fence):]
    if t.endswith("```"):
        t = t[:-3]
    return t.strip()


def _llm(system: str, user: str, json_mode: bool = False) -> str:
    if PROVIDER == "anthropic":
        from anthropic import Anthropic
        c = Anthropic()
        r = c.messages.create(
            model=os.getenv("MODEL", "claude-3-5-sonnet-latest"),
            max_tokens=4000, system=system,
            messages=[{"role": "user", "content": user}])
        return r.content[0].text

    if PROVIDER in ("openai", "groq", "gemini"):
        from openai import OpenAI
        if PROVIDER == "gemini":
            c = OpenAI(
                api_key=os.getenv("GEMINI_API_KEY"),
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/")
            model = os.getenv("MODEL", "gemini-2.5-flash")
        elif PROVIDER == "groq":
            c = OpenAI(api_key=os.getenv("GROQ_API_KEY"),
                       base_url="https://api.groq.com/openai/v1")
            model = os.getenv("MODEL", "llama-3.3-70b-versatile")
        else:
            c = OpenAI()
            model = os.getenv("MODEL", "gpt-4o")
        kwargs = {
            "model": model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": user}],
            "temperature": 0.4,
            "max_tokens": 4000,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        r = c.chat.completions.create(**kwargs)
        return r.choices[0].message.content
    raise RuntimeError("no provider")


async def run_pipeline(prompt: str):
    """Yields stage events. Each LLM call runs in a thread so the SSE
    stream stays responsive."""

    # ---------- STAGE 1: PLAN ----------
    yield {"stage": "plan", "status": "running", "data": None}
    if PROVIDER:
        try:
            raw = await asyncio.to_thread(_llm, PLANNER, prompt)
            plan = json.loads(_strip(raw))
        except Exception as e:
            plan = mock.generate_spec(prompt)
    else:
        await asyncio.sleep(1.0)            # let the UI breathe
        plan = mock.generate_spec(prompt)
    yield {"stage": "plan", "status": "complete", "data": plan}

    # ---------- STAGE 2: CODEGEN ----------
    yield {"stage": "codegen", "status": "running", "data": None}
    if PROVIDER:
        try:
            code = _strip(await asyncio.to_thread(
                _llm, CODEGEN, json.dumps(plan)))
        except Exception as e:
            code = mock.generate_code(plan)
    else:
        await asyncio.sleep(0.8)
        code = mock.generate_code(plan)
    yield {"stage": "codegen", "status": "complete",
           "data": {"code": code}}

    # ---------- STAGE 3: SIMLOG ----------
    yield {"stage": "simlog", "status": "running", "data": None}
    if PROVIDER:
        try:
            sim = json.loads(_strip(await asyncio.to_thread(
                _llm, SIMLOG, json.dumps(plan))))
        except Exception as e:
            sim = mock.generate_simulation(plan)
    else:
        await asyncio.sleep(0.6)
        sim = mock.generate_simulation(plan)
    yield {"stage": "simlog", "status": "complete",
           "data": {"simulation": sim}}

    yield {"stage": "done", "status": "complete", "data": None}