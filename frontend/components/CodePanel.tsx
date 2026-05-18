"use client";
import { useEffect, useRef, useState } from "react";
import { Copy, Check } from "lucide-react";

export default function CodePanel({ code }: { code?: string }) {
  const [shown, setShown] = useState("");
  const [copied, setCopied] = useState(false);
  const ref = useRef<HTMLPreElement>(null);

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

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-forge-line px-3 py-2">
        <span className="font-mono text-[11px] text-forge-dim">
          agent.py
        </span>
        <button
          onClick={() => {
            navigator.clipboard.writeText(code || "");
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }}
          className="flex items-center gap-1 text-[11px] text-forge-dim hover:text-forge-molten"
        >
          {copied ? <Check size={12} /> : <Copy size={12} />}
          {copied ? "copied" : "copy"}
        </button>
      </div>
      <pre
        ref={ref}
        className="min-h-0 flex-1 overflow-auto p-4 text-[11.5px] leading-relaxed text-gray-300"
      >
        {shown || (
          <span className="text-forge-dim">// generating code…</span>
        )}
        {shown && shown.length < (code?.length || 0) && (
          <span className="animate-pulse text-forge-ember">▋</span>
        )}
      </pre>
    </div>
  );
}
