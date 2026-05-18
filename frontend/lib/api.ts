import { Spec } from "./types";

export async function streamGenerate(
  prompt: string,
  onEvent: (ev: any) => void
): Promise<void> {
  const res = await fetch("/api/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt }),
  });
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
    for (const p of parts) {
      const line = p.trim();
      if (line.startsWith("data:")) {
        try {
          onEvent(JSON.parse(line.slice(5).trim()));
        } catch {}
      }
    }
  }
}

export async function getExamples(): Promise<string[]> {
  try {
    const r = await fetch("/api/examples");
    return (await r.json()).examples || [];
  } catch {
    return [];
  }
}

export function exportUrl(id: string, fmt: "zip" | "json") {
  return `/api/export/${id}?format=${fmt}`;
}
