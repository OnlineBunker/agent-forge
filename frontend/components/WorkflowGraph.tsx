"use client";
import { useEffect, useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  BackgroundVariant,
} from "reactflow";
import "reactflow/dist/style.css";
import dagre from "@dagrejs/dagre";
import CustomNode from "./nodes/CustomNode";
import { WfNode, WfEdge } from "@/lib/types";

const nodeTypes = { fx: CustomNode };
const NODE_W = 210;
const NODE_H = 76;

function layout(nodes: WfNode[], edges: WfEdge[]) {
  if (!nodes.length) return [];
  const g = new dagre.graphlib.Graph();
  g.setDefaultEdgeLabel(() => ({}));
  g.setGraph({ rankdir: "TB", nodesep: 50, ranksep: 70 });
  nodes.forEach((n) => g.setNode(n.id, { width: NODE_W, height: NODE_H }));
  edges.forEach((e) => {
    if (g.hasNode(e.source) && g.hasNode(e.target)) {
      g.setEdge(e.source, e.target);
    }
  });
  dagre.layout(g);
  return nodes.map((n) => {
    const pos = g.node(n.id);
    return { ...n, _x: pos.x - NODE_W / 2, _y: pos.y - NODE_H / 2 };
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
