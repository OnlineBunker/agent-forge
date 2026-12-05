"use client";
import { useEffect, useRef, useState } from "react";
import { LogLine } from "@/lib/types";

const COLOR: Record<string, string> = {
  info: "text-gray-400",
  success: "text-forge-cyan",
  warn: "text-forge-molten",
  tool: "text-sky-400",
};

export default function Terminal({
  sim,
  onAgent,
}: {
  sim?: LogLine[];
  onAgent?: (a: string) => void;
}) {
  const [lines, setLines] = useState<LogLine[]>([]);
  const ref = useRef<HTMLDivElement>(null);
  const onAgentRef = useRef(onAgent);
  onAgentRef.current = onAgent;

  useEffect(() => {
    if (!sim?.length) {
      setLines([]);
      return;
    }
    setLines([]);
    let i = 0;
    let alive = true;
    let timer: ReturnType<typeof setTimeout>;
    const tick = () => {
      if (!alive || i >= sim.length) return;
      const ln = sim[i];
      setLines((l) => [...l, ln]);
      onAgentRef.current?.(ln.agent);
      i++;
      timer = setTimeout(tick, 130 + Math.random() * 360);
    };
    timer = setTimeout(tick, 300);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [sim]);

  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [lines]);

  return (
    <div className="flex h-full flex-col bg-black/40">
      <div className="border-b border-forge-line px-3 py-2 font-mono text-[11px] text-forge-dim">
        ● ● ●  execution — sandboxed dry-run
      </div>
      <div
        ref={ref}
        className="min-h-0 flex-1 overflow-auto p-3 font-mono text-[11px] leading-relaxed"
      >
        {lines.length === 0 && (
          <span className="text-forge-dim">$ waiting for build…</span>
        )}
        {lines.map((l, i) => (
          <div key={i} className="mb-0.5">
            <div className="flex gap-2">
              <span className="text-forge-dim">{l.ts}</span>
              <span className="text-forge-ember">[{l.agent}]</span>
              <span className={COLOR[l.level] || "text-gray-300"}>{l.msg}</span>
            </div>
            {l.state_diff && (
              <div className="pl-12 text-[10px] text-forge-dim">
                Δ {JSON.stringify(l.state_diff)}
              </div>
            )}
          </div>
        ))}
        {lines.length > 0 && (
          <span className="animate-pulse text-forge-cyan">▋</span>
        )}
      </div>
    </div>
  );
}
