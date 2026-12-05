from __future__ import annotations
import ast
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main
import mock_engine
import orchestrator
import sandbox
import store
import validator
import compilers


def test_strip_fences_and_none():
    assert orchestrator._strip('```json\n{"a": 1}\n```') == '{"a": 1}'
    assert orchestrator._strip("```python\nx = 1\n```") == "x = 1"
    assert orchestrator._strip("```\nhello\n```") == "hello"
    with pytest.raises(ValueError):
        orchestrator._strip(None)


def test_mock_engine_normal_and_empty_guards():
    spec = mock_engine.generate_spec("Summarize GitHub issues and send Slack alerts.")
    assert {"analysis", "agents", "tools", "workflow", "memory"} <= spec.keys()
    code = mock_engine.generate_code(spec)
    ast.parse(code)

    empty_code = mock_engine.generate_code({"agents": [], "memory": {"schema": []}})
    ast.parse(empty_code)

    empty_sim = mock_engine.generate_simulation({"agents": [], "tools": [], "memory": {"schema": []}})
    assert len(empty_sim) >= 4


@pytest.mark.anyio
async def test_pipeline_emits_fallback_warning_on_llm_error(monkeypatch):
    monkeypatch.setattr(orchestrator, "detect_provider", lambda: "gemini")

    def boom(*_args, **_kwargs):
        raise RuntimeError("rate limit")

    monkeypatch.setattr(orchestrator, "_llm", boom)

    events = [ev async for ev in orchestrator.run_pipeline("Monitor pricing and email weekly report")]
    by_stage = {e["stage"]: e for e in events if e.get("status") == "complete" and e["stage"] != "done"}
    assert set(by_stage) == {"plan", "codegen", "simlog"}
    for st in ("plan", "codegen"):
        assert by_stage[st].get("fallback") is True
        assert "RuntimeError: rate limit" in by_stage[st].get("warning", "")
    assert not by_stage["simlog"].get("fallback")


def test_validator_plan_and_code():
    spec = mock_engine.generate_spec("Summarize GitHub issues and send Slack alerts.")
    validated = validator.validate_plan(spec)
    code = mock_engine.generate_code(validated)
    assert "add_conditional_edges" in code
    assert validator.validate_code(validated, code) == []

    # Missing end node
    no_end = json.loads(json.dumps(validated))
    no_end["workflow"]["nodes"] = [n for n in no_end["workflow"]["nodes"] if n["type"] != "end"]
    no_end["workflow"]["edges"] = [e for e in no_end["workflow"]["edges"] if e["target"] != "end"]
    with pytest.raises(ValueError):
        validator.validate_plan(no_end)

    # Orphan node
    orphan = json.loads(json.dumps(validated))
    orphan["workflow"]["nodes"].append({"id": "n_orphan", "agentId": None, "label": "Orphan", "type": "tool"})
    with pytest.raises(ValueError):
        validator.validate_plan(orphan)

    # Unknown writtenBy
    bad_mem = json.loads(json.dumps(validated))
    bad_mem["memory"]["schema"][0]["writtenBy"] = "ghost_agent"
    with pytest.raises(ValueError):
        validator.validate_plan(bad_mem)

    # Decision node with < 2 outgoing edges
    bad_dec = json.loads(json.dumps(validated))
    bad_dec["workflow"]["edges"] = [e for e in bad_dec["workflow"]["edges"] if not (e["source"] == "n_decide" and e["target"] == "end")]
    with pytest.raises(ValueError):
        validator.validate_plan(bad_dec)

    # Code missing add_conditional_edges and AgentState key
    bad_code = code.replace("add_conditional_edges", "add_edge").replace("context: Dict[str, Any]", "")
    errs = validator.validate_code(validated, bad_code)
    assert any("AgentState missing keys" in e for e in errs)
    assert any("missing add_conditional_edges" in e for e in errs)


def test_store_roundtrip(tmp_path):
    db = tmp_path / "roundtrip.db"
    assert store.get_spec("missing", db) is None
    store.save_spec("s1", {"id": "s1", "prompt": "first"}, db)
    store.save_spec("s2", {"id": "s2", "prompt": "second"}, db)
    assert store.get_spec("s1", db)["prompt"] == "first"
    items = store.list_specs(limit=10, db_path=db)
    assert {x["id"] for x in items} == {"s1", "s2"}


def test_api_contract_generate_spec_and_export(monkeypatch, tmp_path):
    # Avoid sleeping 2.4s in contract tests by patching asyncio.sleep inside orchestrator.
    async def fast_sleep(_delay: float):
        return None

    monkeypatch.setattr(store, "DB_PATH", tmp_path / "api.db")
    monkeypatch.setattr(orchestrator, "detect_provider", lambda: None)
    monkeypatch.setattr(orchestrator.asyncio, "sleep", fast_sleep)

    client = TestClient(main.app)

    assert client.get("/api/health").json()["ok"] is True
    assert len(client.get("/api/examples").json()["examples"]) > 0

    assert client.post("/api/generate", json={"prompt": "   "}).status_code == 422

    with client.stream("POST", "/api/generate", json={"prompt": "Triage support tickets"}) as resp:
        assert resp.status_code == 200
        lines = [ln for ln in resp.iter_lines() if ln.startswith("data:")]

    events = [json.loads(ln[5:].strip()) for ln in lines]
    stages = [e["stage"] for e in events]
    assert stages == ["plan", "plan", "codegen", "codegen", "simlog", "simlog", "done", "stored"]
    sid = events[-1]["id"]

    specs_list = client.get("/api/specs").json()["specs"]
    assert any(s["id"] == sid for s in specs_list)

    spec_resp = client.get(f"/api/spec/{sid}")
    assert spec_resp.status_code == 200
    assert spec_resp.json()["prompt"] == "Triage support tickets"

    json_exp = client.get(f"/api/export/{sid}?format=json")
    assert json_exp.status_code == 200
    assert json_exp.json()["id"] == sid

    zip_exp = client.get(f"/api/export/{sid}?format=zip")
    assert zip_exp.status_code == 200
    pkg_dir = tmp_path / "exported_pkg"
    with zipfile.ZipFile(io.BytesIO(zip_exp.content)) as zf:
        expected_files = {
            "agent.py",
            "tools.py",
            "state.py",
            "tests/test_workflow.py",
            ".env.example",
            "requirements.txt",
            "Dockerfile",
            "spec.json",
            "README.md",
        }
        assert set(zf.namelist()) == expected_files
        ast.parse(zf.read("agent.py").decode())
        zf.extractall(pkg_dir)

    smoke = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=pkg_dir, capture_output=True, text=True)
    assert smoke.returncode == 0, smoke.stdout + smoke.stderr

    # Iterative refinement endpoint
    assert client.post(f"/api/refine/{sid}", json={"instruction": "  "}).status_code == 422
    assert client.post("/api/refine/missing", json={"instruction": "Add approval"}).status_code == 404
    with client.stream("POST", f"/api/refine/{sid}", json={"instruction": "Add a human approval gate"}) as rresp:
        assert rresp.status_code == 200
        rlines = [ln for ln in rresp.iter_lines() if ln.startswith("data:")]
    revents = [json.loads(ln[5:].strip()) for ln in rlines]
    assert revents[-1]["stage"] == "stored"
    new_sid = revents[-1]["id"]
    assert new_sid != sid
    refined = client.get(f"/api/spec/{new_sid}").json()
    assert refined["parent_id"] == sid
    assert any(a["id"] == "agent_approval" for a in refined["agents"])
    assert validator.validate_code(refined, refined["code"]) == []

    assert client.get("/api/spec/missing").status_code == 404
    assert client.get("/api/export/missing").status_code == 404


@pytest.mark.anyio
async def test_self_repair_recovers_from_invalid_first_attempt(monkeypatch):
    valid_spec = mock_engine.generate_spec("Summarize GitHub issues")
    valid_code = mock_engine.generate_code(valid_spec)
    calls = {"plan": 0, "codegen": 0}

    def fake_llm(system: str, user: str, json_mode: bool = False, **_kwargs) -> str:
        if json_mode:
            calls["plan"] += 1
            if calls["plan"] == 1:
                return json.dumps({"broken": True})
            return json.dumps(valid_spec)
        calls["codegen"] += 1
        if calls["codegen"] == 1:
            return "def broken(:"
        return valid_code

    monkeypatch.setattr(orchestrator, "detect_provider", lambda: "gemini")
    monkeypatch.setattr(orchestrator, "_llm", fake_llm)

    events = [ev async for ev in orchestrator.run_pipeline("Summarize GitHub issues")]
    repairs = [e for e in events if e.get("status") == "repairing"]
    assert [r["stage"] for r in repairs] == ["plan", "codegen"]
    completes = {e["stage"]: e for e in events if e.get("status") == "complete" and e["stage"] != "done"}
    assert completes["plan"].get("repairs") == 1
    assert completes["codegen"].get("repairs") == 1
    assert not completes["plan"].get("fallback")
    assert not completes["codegen"].get("fallback")


def test_sandbox_dry_run_captures_state_diff_and_rejects_broken_code():
    spec = mock_engine.generate_spec("Monitor pricing and email weekly report")
    code = mock_engine.generate_code(spec)
    trace = sandbox.run_dry_run(spec, code)
    assert any(line.get("state_diff") for line in trace)
    assert trace[-1]["level"] == "success"

    with pytest.raises(RuntimeError):
        sandbox.run_dry_run(spec, "def bad(:\n")


def test_multi_framework_compilers_and_routes(monkeypatch, tmp_path):
    async def fast_sleep(_delay: float):
        return None

    monkeypatch.setattr(store, "DB_PATH", tmp_path / "compilers.db")
    monkeypatch.setattr(orchestrator, "detect_provider", lambda: None)
    monkeypatch.setattr(orchestrator.asyncio, "sleep", fast_sleep)

    client = TestClient(main.app)
    with client.stream("POST", "/api/generate", json={"prompt": "Summarize GitHub issues"}) as resp:
        lines = [ln for ln in resp.iter_lines() if ln.startswith("data:")]
    sid = json.loads(lines[-1][5:].strip())["id"]

    for target in compilers.TARGETS:
        res = client.get(f"/api/compile/{sid}?target={target}")
        assert res.status_code == 200
        ast.parse(res.json()["code"])

    assert client.get(f"/api/compile/{sid}?target=unknown").status_code == 400
    assert client.get(f"/api/export/{sid}?target=unknown").status_code == 400

    crew_zip = client.get(f"/api/export/{sid}?target=crewai")
    assert crew_zip.status_code == 200
    crew_dir = tmp_path / "crew_pkg"
    with zipfile.ZipFile(io.BytesIO(crew_zip.content)) as zf:
        assert "crewai" in zf.read("requirements.txt").decode()
        zf.extractall(crew_dir)
    smoke = subprocess.run([sys.executable, "-m", "pytest", "-q"], cwd=crew_dir, capture_output=True, text=True)
    assert smoke.returncode == 0, smoke.stdout + smoke.stderr


def test_telemetry_and_byok_never_persisted(monkeypatch, tmp_path):
    async def fast_sleep(_delay: float):
        return None

    db_path = tmp_path / "byok.db"
    monkeypatch.setattr(store, "DB_PATH", db_path)
    monkeypatch.setattr(orchestrator, "detect_provider", lambda: "gemini")
    monkeypatch.setattr(orchestrator.asyncio, "sleep", fast_sleep)

    client = TestClient(main.app)
    with client.stream(
        "POST",
        "/api/generate",
        json={"prompt": "Monitor pricing", "provider": "mock", "api_key": "secret-byok-key"},
    ) as resp:
        assert resp.status_code == 200
        lines = [ln for ln in resp.iter_lines() if ln.startswith("data:")]

    events = [json.loads(ln[5:].strip()) for ln in lines]
    done_ev = next(e for e in events if e["stage"] == "done")
    assert done_ev["data"]["telemetry"]["provider"] == "offline-mock"
    sid = events[-1]["id"]

    stored = client.get(f"/api/spec/{sid}").json()
    assert stored["telemetry"]["total_tokens"] > 0
    assert "secret-byok-key" not in json.dumps(stored)
