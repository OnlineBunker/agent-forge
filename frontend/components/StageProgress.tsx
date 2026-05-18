"use client";
import { Loader2, CheckCircle2, Circle } from "lucide-react";

const STAGES = [
  { key: "plan", label: "Analyzing & designing architecture" },
  { key: "codegen", label: "Generating agent code" },
  { key: "simlog", label: "Simulating execution" },
];

export default function StageProgress({
  status,
}: {
  status: Record<string, "running" | "complete" | undefined>;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
      {STAGES.map((s) => {
        const st = status[s.key];
        return (
          <div key={s.key} className="flex items-center gap-2 text-xs">
            {st === "complete" ? (
              <CheckCircle2 size={14} className="text-forge-cyan" />
            ) : st === "running" ? (
              <Loader2
                size={14}
                className="animate-spin text-forge-ember"
              />
            ) : (
              <Circle size={14} className="text-forge-dim" />
            )}
            <span
              className={
                st === "complete"
                  ? "text-gray-300"
                  : st === "running"
                  ? "text-forge-molten"
                  : "text-forge-dim"
              }
            >
              {s.label}
            </span>
          </div>
        );
      })}
    </div>
  );
}
