"use client";
import { Handle, Position } from "reactflow";
import {
  Play,
  Flag,
  GitBranch,
  Bot,
  Wrench,
} from "lucide-react";

const META: Record<string, { icon: any; ring: string; bg: string }> = {
  start: { icon: Play, ring: "border-forge-cyan", bg: "bg-forge-cyan/10" },
  end: { icon: Flag, ring: "border-forge-cyan", bg: "bg-forge-cyan/10" },
  decision: {
    icon: GitBranch,
    ring: "border-forge-molten",
    bg: "bg-forge-molten/10",
  },
  tool: { icon: Wrench, ring: "border-forge-line", bg: "bg-forge-panel" },
  agent: { icon: Bot, ring: "border-forge-ember", bg: "bg-forge-ember/10" },
};

export default function CustomNode({ data }: { data: any }) {
  const m = META[data.kind] || META.agent;
  const Icon = m.icon;
  const diamond = data.kind === "decision";
  return (
    <div
      className={`animate-pop rounded-xl border ${m.ring} ${m.bg} ${
        data.active ? "animate-glow" : ""
      } px-4 py-3 ${diamond ? "rotate-0" : ""}`}
      style={{ minWidth: 168 }}
    >
      <Handle
        type="target"
        position={Position.Top}
        className="!bg-forge-ember !h-1.5 !w-1.5 !border-0"
      />
      <div className="flex items-center gap-2">
        <Icon size={15} className="text-forge-molten" />
        <span className="font-display text-[13px] font-bold text-white">
          {data.label}
        </span>
      </div>
      <div className="mt-0.5 text-[10px] uppercase tracking-wider text-forge-dim">
        {data.kind}
      </div>
      <Handle
        type="source"
        position={Position.Bottom}
        className="!bg-forge-ember !h-1.5 !w-1.5 !border-0"
      />
    </div>
  );
}
