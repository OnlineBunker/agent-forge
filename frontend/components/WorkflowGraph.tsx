"use client";
import { useEffect, useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  BackgroundVariant,
} from "reactflow";
import "reactflow/dist/style.css";
import CustomNode from "./nodes/CustomNode";
import { WfNode, WfEdge } from "@/lib/types";

const nodeTypes = { fx: CustomNode };

/** Greedy layered layout: BFS depth from start = row, siblings spread by col */
function layout(nodes: WfNode[], edges: WfEdge[]) {
  const depth: Record<string, number> = {};
  const start = nodes.find((n) => n.type === "start")?.id || nodes[0]?.id;
  const adj: Record<string, string[]> = {};
  edges.forEach((e) => (adj[e.source] ??= []).push(e.target));
  const q = [start];
  depth[start] = 0;
  while (q.length) {
    const cur = q.shift()!;
    (adj[cur] || []).forEach((nx) => {
      if (depth[nx] === undefined) {
        depth[nx] = depth[cur] + 1;
        q.push(nx);
      }
    });
  }
  const perRow: Record<number, number> = {};
  return nodes.map((n) => {
    const d = depth[n.id] ?? 0;
    const col = perRow[d] || 0;
    perRow[d] = col + 1;
    return { ...n, _x: 120 + col * 250, _y: 60 + d * 145 };
  });
}

export default function WorkflowGraph({
  workflow,
  activeAgentId,
}: {
  workflow?: { nodes: WfNode[]; edges: WfEdge[] };
  activeAgentId?: string | null;
}) {
  const [shown, setShown] = useState(0);

  const laid = useMemo(
    () => (workflow ? layout(workflow.nodes, workflow.edges) : []),
    [workflow]
  );

  useEffect(() => {
    if (!workflow) return;
    setShown(0);
    const t = setInterval(
      () =>
        setShown((s) => {
          if (s >= workflow.nodes.length) {
            clearInterval(t);
            return s;
          }
          return s + 1;
        }),
      420
    );
    return () => clearInterval(t);
  }, [workflow]);

  if (!workflow)
    return (
      <div className="flex h-full items-center justify-center text-sm text-forge-dim">
        Awaiting architecture…
      </div>
    );

  const visible = laid.slice(0, shown);
  const visibleIds = new Set(visible.map((n) => n.id));

  const rfNodes = visible.map((n: any) => ({
    id: n.id,
    type: "fx",
    position: { x: n._x, y: n._y },
    data: {
      label: n.label,
      kind: n.type,
      active: n.agentId && n.agentId === activeAgentId,
    },
  }));
  const rfEdges = workflow.edges
    .filter((e) => visibleIds.has(e.source) && visibleIds.has(e.target))
    .map((e, i) => ({
      id: "e" + i,
      source: e.source,
      target: e.target,
      label: e.label,
      animated: true,
    }));

  return (
    <ReactFlow
      nodes={rfNodes}
      edges={rfEdges}
      nodeTypes={nodeTypes}
      fitView
      fitViewOptions={{ padding: 0.25 }}
      proOptions={{ hideAttribution: true }}
      nodesDraggable={false}
      nodesConnectable={false}
    >
      <Background
        variant={BackgroundVariant.Dots}
        gap={22}
        size={1}
        color="#26262b"
      />
      <Controls showInteractive={false} />
    </ReactFlow>
  );
}
