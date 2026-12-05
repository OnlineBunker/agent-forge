"use client";
import { Fragment, useEffect, useRef, useState } from "react";
import { Copy, Check } from "lucide-react";

const TOKEN_RE =
  /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|\b(from|import|as|class|def|return|if|elif|else|for|in|while|try|except|raise|with|pass|None|True|False|and|or|not|is|lambda|async|await)\b|\b(TypedDict|List|Dict|Any|StateGraph|END|str|int|bool|float|logging)\b|\b(\d+(?:\.\d+)?)\b/g;

function highlightPython(code: string) {
  const parts: React.ReactNode[] = [];
  let last = 0;
  let k = 0;
  for (const m of code.matchAll(TOKEN_RE)) {
    const idx = m.index ?? 0;
    if (idx > last) parts.push(code.slice(last, idx));
    const cls = m[1]
      ? "text-forge-dim italic"
      : m[2]
      ? "text-emerald-400"
      : m[3]
      ? "text-forge-ember"
      : m[4]
      ? "text-forge-cyan"
      : "text-forge-molten";
    parts.push(
      <span key={k++} className={cls}>
        {m[0]}
      </span>
    );
    last = idx + m[0].length;
  }
  if (last < code.length) parts.push(code.slice(last));
  return <Fragment>{parts}</Fragment>;
}

export default function CodePanel({
  code,
  files,
}: {
  code?: string;
  files?: Record<string, string>;
}) {
  const [shown, setShown] = useState("");
  const [copied, setCopied] = useState(false);
  const [activeFile, setActiveFile] = useState("agent.py");
  const ref = useRef<HTMLPreElement>(null);
  const copyTimer = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => () => clearTimeout(copyTimer.current), []);

  const fileNames = files ? Object.keys(files) : ["agent.py"];
  useEffect(() => {
    if (files && !files[activeFile]) setActiveFile("agent.py");
  }, [files, activeFile]);

  useEffect(() => {
    if (!code) {
      setShown("");
      return;
    }
    let i = 0;
    const step = Math.max(3, Math.floor(code.length / 240));
    const t = setInterval(() => {
      i += step;
      if (i >= code.length) {
        setShown(code);
        clearInterval(t);
        requestAnimationFrame(() => {
          if (ref.current) ref.current.scrollTop = 0;
        });
        return;
      }
      setShown(code.slice(0, i));
      if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
    }, 16);
    return () => clearInterval(t);
  }, [code]);

  const activeText =
    activeFile === "agent.py" ? shown : files?.[activeFile] || "";
  const copyText =
    activeFile === "agent.py" ? code || "" : files?.[activeFile] || "";

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between gap-2 border-b border-forge-line px-3 py-1.5">
        <div className="flex min-w-0 items-center gap-1 overflow-x-auto">
          {fileNames.map((name) => (
            <button
              key={name}
              onClick={() => setActiveFile(name)}
              className={`shrink-0 rounded px-2 py-0.5 font-mono text-[11px] ${
                activeFile === name
                  ? "bg-forge-ember/15 text-forge-molten"
                  : "text-forge-dim hover:text-white"
              }`}
            >
              {name}
            </button>
          ))}
        </div>
        <button
          onClick={() => {
            navigator.clipboard
              ?.writeText(copyText)
              .then(() => {
                setCopied(true);
                clearTimeout(copyTimer.current);
                copyTimer.current = setTimeout(() => setCopied(false), 1500);
              })
              .catch(() => {});
          }}
          className="flex shrink-0 items-center gap-1 text-[11px] text-forge-dim hover:text-forge-molten"
        >
          {copied ? <Check size={12} /> : <Copy size={12} />}
          {copied ? "copied" : "copy"}
        </button>
      </div>
      <pre
        ref={ref}
        className="min-h-0 flex-1 overflow-auto p-4 text-[11.5px] leading-relaxed text-gray-300"
      >
        {activeText ? (
          highlightPython(activeText)
        ) : (
          <span className="text-forge-dim">// generating code…</span>
        )}
        {activeFile === "agent.py" &&
          shown &&
          shown.length < (code?.length || 0) && (
            <span className="animate-pulse text-forge-ember">▋</span>
          )}
      </pre>
    </div>
  );
}
