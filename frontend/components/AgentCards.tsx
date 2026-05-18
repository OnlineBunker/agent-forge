"use client";
import { Agent } from "@/lib/types";
import * as Icons from "lucide-react";

const ICON: Record<string, keyof typeof Icons> = {
  github: "Github",
  search: "Search",
  brain: "BrainCircuit",
  bell: "Bell",
  database: "Database",
  code: "Code2",
  mail: "Mail",
  filter: "Filter",
  chart: "BarChart3",
  shield: "Shield",
  api: "Plug",
  file: "FileText",
};

export default function AgentCards({ agents }: { agents?: Agent[] }) {
  if (!agents?.length)
    return (
      <p className="p-4 text-xs text-forge-dim">No agents yet.</p>
    );
  return (
    <div className="grid gap-3 p-1">
      {agents.map((a, i) => {
        const I = (Icons[ICON[a.icon] || "Bot"] ||
          Icons.Bot) as any;
        return (
          <div
            key={a.id}
            className="glass animate-pop rounded-xl border-forge-line p-4"
            style={{ animationDelay: `${i * 120}ms` }}
          >
            <div className="flex items-start gap-3">
              <div className="rounded-lg bg-forge-ember/15 p-2">
                <I size={18} className="text-forge-ember" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between">
                  <h3 className="font-display text-sm font-bold text-white">
                    {a.name}
                  </h3>
                  <span className="rounded bg-forge-panel px-1.5 py-0.5 text-[9px] text-forge-dim">
                    {a.id}
                  </span>
                </div>
                <p className="mt-0.5 text-[11px] text-forge-dim">
                  {a.role}
                </p>
                <ul className="mt-2 space-y-1">
                  {a.responsibilities.map((r, j) => (
                    <li
                      key={j}
                      className="flex gap-1.5 text-[11px] text-gray-400"
                    >
                      <span className="text-forge-cyan">▸</span>
                      {r}
                    </li>
                  ))}
                </ul>
                {a.tools.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1">
                    {a.tools.map((t) => (
                      <span
                        key={t}
                        className="rounded border border-forge-line px-1.5 py-0.5 text-[9px] text-forge-molten"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
