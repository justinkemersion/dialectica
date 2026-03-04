"use client";

import dynamic from "next/dynamic";
import { useMemo } from "react";

type NodeType = "Concept" | "Person" | "Location";

export interface GraphNode {
  id: string;
  label: string;
  type: NodeType;
}

export interface GraphEdge {
  source: string;
  target: string;
  relationship: string;
}

export interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

const ForceGraph2D = dynamic(
  // eslint-disable-next-line @typescript-eslint/ban-ts-comment
  // @ts-expect-error react-force-graph-2d has no default TS export typing here
  () => import("react-force-graph-2d"),
  { ssr: false }
);

interface Props {
  graph: GraphData | null;
  onSelectNode: (node: GraphNode) => void;
  hiddenTypes: Set<NodeType>;
}

export function SocraticGraph({ graph, onSelectNode, hiddenTypes }: Props) {
  const data = useMemo(() => {
    if (!graph) return { nodes: [], links: [] as any[] };
    const nodes = graph.nodes.filter((n) => !hiddenTypes.has(n.type));
    const nodeIds = new Set(nodes.map((n) => n.id));
    const links = graph.edges.filter(
      (e) => nodeIds.has(e.source) && nodeIds.has(e.target)
    );
    return { nodes, links };
  }, [graph, hiddenTypes]);

  if (!graph) {
    return (
      <div className="flex h-full items-center justify-center text-slate-400">
        Loading graph…
      </div>
    );
  }

  return (
    <div className="h-full w-full">
      <ForceGraph2D
        graphData={data}
        nodeId="id"
        nodeLabel={(n: any) => `${n.label} (${n.type})`}
        linkDirectionalArrowLength={4}
        linkDirectionalArrowRelPos={1}
        linkColor={() => "rgba(148,163,184,0.6)"}
        nodeCanvasObject={(node: any, ctx, globalScale) => {
          const label = node.label as string;
          const fontSize = 12 / globalScale;
          const radius = 4;

          let color = "#38bdf8";
          if (node.type === "Person") color = "#a855f7";
          if (node.type === "Location") color = "#f97316";

          ctx.beginPath();
          ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
          ctx.fillStyle = color;
          ctx.fill();

          ctx.font = `${fontSize}px system-ui`;
          ctx.fillStyle = "rgba(226,232,240,0.9)";
          ctx.fillText(label, node.x + radius + 2, node.y + radius + 2);
        }}
        onNodeClick={(n: any) => onSelectNode(n as GraphNode)}
      />
    </div>
  );
}

