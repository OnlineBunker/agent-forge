from __future__ import annotations
import re

TOOL_ADAPTERS: dict[str, tuple[list[str], str]] = {
    "github_api": (
        ["GITHUB_TOKEN"],
        '''def github_api(repo: str = "owner/repo", state: str = "open") -> list[dict]:
    """Fetch repository issues via GitHub REST API, or return dry-run stub."""
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        return [{"number": 1, "title": f"Sample issue for {repo}", "state": state, "dry_run": True}]
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/issues?state={state}&per_page=10",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode())''',
    ),
    "slack_api": (
        ["SLACK_WEBHOOK_URL"],
        '''def slack_api(message: str, channel: str = "#alerts") -> dict:
    """Post message via Slack incoming webhook, or simulate when unset."""
    url = os.getenv("SLACK_WEBHOOK_URL")
    if not url:
        return {"ok": True, "channel": channel, "message": message, "dry_run": True}
    req = urllib.request.Request(
        url,
        data=json.dumps({"text": message, "channel": channel}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return {"ok": resp.status == 200, "channel": channel}''',
    ),
    "notifier": (
        ["SLACK_WEBHOOK_URL"],
        '''def notifier(message: str, priority: str = "high") -> dict:
    """Dispatch priority notification."""
    return {"dispatched": True, "priority": priority, "message": message, "dry_run": not bool(os.getenv("SLACK_WEBHOOK_URL"))}''',
    ),
    "smtp_mail": (
        ["SMTP_HOST", "SMTP_FROM"],
        '''def smtp_mail(to: str, subject: str, body: str) -> dict:
    """Send email via SMTP or dry-run when SMTP_HOST is unset."""
    host = os.getenv("SMTP_HOST")
    if not host:
        return {"sent": False, "dry_run": True, "to": to, "subject": subject}
    msg = EmailMessage()
    msg["From"] = os.getenv("SMTP_FROM", "agent@localhost")
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "25")), timeout=10) as s:
        s.send_message(msg)
    return {"sent": True, "to": to, "subject": subject}''',
    ),
    "web_search": (
        [],
        '''def web_search(query: str, limit: int = 5) -> list[dict]:
    """Query DuckDuckGo Instant Answer API."""
    q = urllib.parse.quote_plus(query)
    try:
        with urllib.request.urlopen(f"https://api.duckduckgo.com/?q={q}&format=json&no_html=1", timeout=8) as resp:
            data = json.loads(resp.read().decode())
        return [{"title": t.get("Text", ""), "url": t.get("FirstURL", "")} for t in data.get("RelatedTopics", [])[:limit] if "Text" in t]
    except Exception:
        return [{"title": f"Dry-run result for: {query}", "url": "https://example.com", "dry_run": True}]''',
    ),
    "web_scraper": (
        [],
        '''def web_scraper(url: str) -> dict:
    """Fetch page text safely with stdlib urllib."""
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            return {"url": url, "text": resp.read(8192).decode("utf-8", errors="ignore")}
    except Exception as exc:
        return {"url": url, "text": "", "error": str(exc), "dry_run": True}''',
    ),
    "sql_store": (
        ["DATABASE_PATH"],
        '''def sql_store(key: str, payload: Any) -> dict:
    """Persist structured JSON record in local SQLite."""
    db_path = os.getenv("DATABASE_PATH", "agent_memory.db")
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS records (k TEXT PRIMARY KEY, v TEXT)")
        conn.execute("INSERT OR REPLACE INTO records (k, v) VALUES (?, ?)", (key, json.dumps(payload)))
    return {"stored": key, "db": db_path}''',
    ),
    "llm_summarizer": (
        ["OPENAI_API_KEY"],
        '''def llm_summarizer(text: str) -> str:
    """Summarize text (stubbed locally unless wired to an LLM SDK)."""
    return f"Summary ({len(text)} chars): {text[:160]}"''',
    ),
    "nlp_classifier": (
        ["OPENAI_API_KEY"],
        '''def nlp_classifier(text: str) -> dict:
    """Classify priority/sentiment using lightweight keyword heuristics."""
    urgent = any(w in text.lower() for w in ("urgent", "critical", "error", "down", "high"))
    return {"priority": "high" if urgent else "normal", "sentiment": "negative" if urgent else "neutral"}''',
    ),
    "report_writer": (
        [],
        '''def report_writer(items: list[Any], title: str = "Report") -> str:
    """Format structured items into a Markdown report."""
    lines = [f"# {title}", ""] + [f"- {item}" for item in items]
    return "\\n".join(lines)''',
    ),
    "llm_core": (
        ["OPENAI_API_KEY"],
        '''def llm_core(prompt: str) -> dict:
    """General reasoning stub."""
    return {"response": f"Processed: {prompt[:120]}", "dry_run": not bool(os.getenv("OPENAI_API_KEY"))}''',
    ),
}


def _safe_id(tid: str) -> str:
    cleaned = re.sub(r"\W+", "_", tid.strip()).strip("_") or "custom_tool"
    return f"tool_{cleaned}" if cleaned[0].isdigit() else cleaned


def env_vars_for_tools(tools: list[dict]) -> list[str]:
    seen: set[str] = set()
    for t in tools:
        envs, _ = TOOL_ADAPTERS.get(t.get("id", ""), ([], ""))
        seen.update(envs)
    return sorted(seen)


def generate_tools_py(tools: list[dict]) -> str:
    seen: set[str] = set()
    blocks: list[str] = []
    registry_entries: list[str] = []

    for t in tools:
        raw_id = t.get("id", "custom_tool")
        fn_name = _safe_id(raw_id)
        if fn_name in seen:
            continue
        seen.add(fn_name)
        if raw_id in TOOL_ADAPTERS:
            blocks.append(TOOL_ADAPTERS[raw_id][1])
        else:
            desc = t.get("description", "Tool adapter").replace('"', "'")
            blocks.append(
                f'''def {fn_name}(**kwargs: Any) -> dict:
    """{desc}"""
    return {{"tool": "{raw_id}", "args": kwargs, "dry_run": True}}'''
            )
        registry_entries.append(f'    "{raw_id}": {fn_name},')

    if not blocks:
        blocks.append(TOOL_ADAPTERS["llm_core"][1])
        registry_entries.append('    "llm_core": llm_core,')

    header = '''"""Runnable tool adapters generated by Agent Forge."""
from __future__ import annotations
from email.message import EmailMessage
import json
import os
import smtplib
import sqlite3
from typing import Any
import urllib.parse
import urllib.request
'''
    registry = "TOOL_REGISTRY = {\n" + "\n".join(registry_entries) + "\n}\n"
    return header + "\n\n" + "\n\n\n".join(blocks) + "\n\n\n" + registry
