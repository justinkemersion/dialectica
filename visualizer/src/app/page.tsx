"use client";

import { useEffect, useMemo, useState } from "react";
import { SocraticGraph, type GraphData, type GraphNode } from "../components/SocraticGraph";
import { Sidebar, type NodeDetail } from "../components/Sidebar";

const API_BASE =
  process.env.NEXT_PUBLIC_DIALECTICA_API_URL ?? "http://localhost:8000";

async function fetchGraph(): Promise<GraphData> {
  // Try API first, then fall back to static JSON.
  try {
    const res = await fetch(`${API_BASE}/graph/overview`);
    if (res.ok) {
      const data = await res.json();
      return { nodes: data.nodes, edges: data.edges };
    }
  } catch {
    // ignore and fall back
  }

  const res = await fetch("/graph_data.json");
  if (!res.ok) {
    throw new Error("Unable to load graph data.");
  }
  const json = await res.json();
  return { nodes: json.nodes, edges: json.edges };
}

async function fetchNodeDetail(id: string): Promise<NodeDetail | null> {
  try {
    const res = await fetch(`${API_BASE}/nodes/${encodeURIComponent(id)}`);
    if (!res.ok) return null;
    return (await res.json()) as NodeDetail;
  } catch {
    return null;
  }
}

export default function Page() {
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const [detail, setDetail] = useState<NodeDetail | null>(null);
  const [hiddenTypes, setHiddenTypes] = useState<Set<GraphNode["type"]>>(
    () => new Set()
  );

  useEffect(() => {
    void (async () => {
      try {
        const g = await fetchGraph();
        setGraph(g);
      } catch (e) {
        console.error(e);
      }
    })();
  }, []);

  useEffect(() => {
    if (!selected) {
      setDetail(null);
      return;
    }
    void (async () => {
      const d = await fetchNodeDetail(selected.id);
      if (d) {
        setDetail(d);
      } else {
        // Fallback: synthesize a minimal detail from the local graph.
        if (!graph) return;
        const node = graph.nodes.find((n) => n.id === selected.id);
        if (!node) return;
        const edges = graph.edges.filter(
          (e) => e.source === node.id || e.target === node.id
        );
        setDetail({
          node,
          description: "",
          edges,
          passages: []
        });
      }
    })();
  }, [selected, graph]);

  const nodes = useMemo(() => graph?.nodes ?? [], [graph]);

  const handleToggleType = (type: GraphNode["type"]) => {
    setHiddenTypes((prev) => {
      const next = new Set(prev);
      if (next.has(type)) {
        next.delete(type);
      } else {
        next.add(type);
      }
      return next;
    });
  };

  const handleSelectNodeById = (id: string) => {
    const node = nodes.find((n) => n.id === id);
    if (node) setSelected(node);
  };

  return (
    <main className="flex min-h-screen flex-col px-4 py-4 md:px-8 md:py-6">
      <div className="flex h-[80vh] flex-col gap-4 rounded-3xl border border-slate-800/60 bg-slate-950/40 p-4 shadow-glass backdrop-blur-2xl md:h-[88vh] md:flex-row">
        <div className="flex-1 overflow-hidden rounded-2xl border border-slate-800/80 bg-slate-950/70">
          <SocraticGraph
            graph={graph}
            onSelectNode={(n) => setSelected(n)}
            hiddenTypes={hiddenTypes}
          />
        </div>
        <Sidebar
          nodes={nodes}
          selected={selected}
          detail={detail}
          onSelectNode={handleSelectNodeById}
          onToggleType={handleToggleType}
          hiddenTypes={hiddenTypes}
        />
      </div>
    </main>
  );
}

