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

  useEffect(() => {
    if (!sim?.length) {
      setLines([]);
      return;
    }
    setLines([]);
    let i = 0;
    let alive = true;
    const tick = () => {
      if (!alive || i >= sim.length) return;
      const ln = sim[i];
      setLines((l) => [...l, ln]);
      onAgent?.(ln.agent);
      i++;
      setTimeout(tick, 130 + Math.random() * 360);
    };
    const id = setTimeout(tick, 300);
    return () => {
      alive = false;
      clearTimeout(id);
    };
  }, [sim]);

  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight;
  }, [lines]);

  return (
    <div className="flex h-full flex-col bg-black/40">
      <div className="border-b border-forge-line px-3 py-2 font-mono text-[11px] text-forge-dim">
        ● ● ●  execution — simulated runtime
      </div>
      <div
        ref={ref}
        className="min-h-0 flex-1 overflow-auto p-3 font-mono text-[11px] leading-relaxed"
      >
        {lines.length === 0 && (
          <span className="text-forge-dim">$ waiting for build…</span>
        )}
        {lines.map((l, i) => (
          <div key={i} className="flex gap-2">
            <span className="text-forge-dim">{l.ts}</span>
            <span className="text-forge-ember">
              [{l.agent}]
            </span>
            <span className={COLOR[l.level] || "text-gray-300"}>
              {l.msg}
            </span>
          </div>
        ))}
        {lines.length > 0 && (
          <span className="animate-pulse text-forge-cyan">▋</span>
        )}
      </div>
    </div>
  );
}
