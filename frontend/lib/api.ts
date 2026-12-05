import {
  FrameworkTarget,
  ProviderConfig,
  Spec,
  SpecSummary,
  StreamEvent,
} from "./types";

const CFG_KEY = "forge_provider_cfg";

export function loadProviderCfg(): ProviderConfig {
  if (typeof window === "undefined") return {};
  try {
    return JSON.parse(sessionStorage.getItem(CFG_KEY) || "{}");
  } catch {
    return {};
  }
}

export function saveProviderCfg(cfg: ProviderConfig): void {
  if (typeof window === "undefined") return;
  const clean: ProviderConfig = {};
  if (cfg.provider && cfg.provider !== "auto") clean.provider = cfg.provider;
  if (cfg.model?.trim()) clean.model = cfg.model.trim();
  if (cfg.api_key?.trim()) clean.api_key = cfg.api_key.trim();
  if (Object.keys(clean).length) {
    sessionStorage.setItem(CFG_KEY, JSON.stringify(clean));
  } else {
    sessionStorage.removeItem(CFG_KEY);
  }
}

function parseSseChunk(chunk: string, onEvent: (ev: StreamEvent) => void) {
  const line = chunk.trim();
  if (!line.startsWith("data:")) return;
  try {
    onEvent(JSON.parse(line.slice(5).trim()));
  } catch {}
}

async function streamSse(
  url: string,
  body: Record<string, unknown>,
  onEvent: (ev: StreamEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  if (!res.body) throw new Error("no stream");
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    const parts = buf.split("\n\n");
    buf = parts.pop() || "";
    for (const p of parts) parseSseChunk(p, onEvent);
  }
  if (buf.trim()) parseSseChunk(buf, onEvent);
}

export function streamGenerate(
  prompt: string,
  onEvent: (ev: StreamEvent) => void,
  signal?: AbortSignal,
  cfg?: ProviderConfig
): Promise<void> {
  return streamSse("/api/generate", { prompt, ...cfg }, onEvent, signal);
}

export function streamRefine(
  id: string,
  instruction: string,
  onEvent: (ev: StreamEvent) => void,
  signal?: AbortSignal,
  cfg?: ProviderConfig
): Promise<void> {
  return streamSse(
    `/api/refine/${encodeURIComponent(id)}`,
    { instruction, ...cfg },
    onEvent,
    signal
  );
}

export async function listSpecs(limit = 10): Promise<SpecSummary[]> {
  try {
    const res = await fetch(`/api/specs?limit=${limit}`);
    if (!res.ok) return [];
    return (await res.json()).specs || [];
  } catch {
    return [];
  }
}

export async function compileSpec(
  id: string,
  target: FrameworkTarget
): Promise<{ id: string; target: FrameworkTarget; code: string }> {
  const res = await fetch(
    `/api/compile/${encodeURIComponent(id)}?target=${encodeURIComponent(target)}`
  );
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function getSpec(
  id: string,
  signal?: AbortSignal
): Promise<Spec> {
  const res = await fetch(`/api/spec/${encodeURIComponent(id)}`, { signal });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

export async function getExamples(): Promise<string[]> {
  try {
    const r = await fetch("/api/examples");
    return (await r.json()).examples || [];
  } catch {
    return [];
  }
}

export function exportUrl(
  id: string,
  fmt: "zip" | "json",
  target: FrameworkTarget = "langgraph"
) {
  return `/api/export/${id}?format=${fmt}&target=${target}`;
}
