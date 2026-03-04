"use client";

import { useEffect, useMemo, useState } from "react";
import { SocraticGraph, type GraphData, type GraphNode } from "../components/SocraticGraph";
import { Sidebar, type NodeDetail } from "../components/Sidebar";

const API_BASE =
  process.env.NEXT_PUBLIC_DIALECTICA_API_URL ?? "http://localhost:8000";

async function fetchGraph(work?: string | null): Promise<GraphData> {
  // Try API first, then fall back to static JSON.
  try {
    const url = work
      ? `${API_BASE}/graph/overview?work=${encodeURIComponent(work)}`
      : `${API_BASE}/graph/overview`;
    const res = await fetch(url);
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

async function fetchNodeDetail(id: string, work?: string | null): Promise<NodeDetail | null> {
  try {
    const url = work
      ? `${API_BASE}/nodes/${encodeURIComponent(id)}?work=${encodeURIComponent(work)}`
      : `${API_BASE}/nodes/${encodeURIComponent(id)}`;
    const res = await fetch(url);
    if (!res.ok) return null;
    return (await res.json()) as NodeDetail;
  } catch {
    return null;
  }
}

const WORK_OPTIONS: { value: string; label: string }[] = [
  { value: "", label: "All works" },
  { value: "plato/republic", label: "Plato: Republic" },
];

export default function Page() {
  const [graph, setGraph] = useState<GraphData | null>(null);
  const [selected, setSelected] = useState<GraphNode | null>(null);
  const [detail, setDetail] = useState<NodeDetail | null>(null);
  const [hiddenTypes, setHiddenTypes] = useState<Set<GraphNode["type"]>>(
    () => new Set()
  );
  const [workFilter, setWorkFilter] = useState<string>("");

  useEffect(() => {
    void (async () => {
      try {
        const g = await fetchGraph(workFilter || null);
        setGraph(g);
      } catch (e) {
        console.error(e);
      }
    })();
  }, [workFilter]);

  useEffect(() => {
    if (!selected) {
      setDetail(null);
      return;
    }
    void (async () => {
      const d = await fetchNodeDetail(selected.id, workFilter || null);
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
  }, [selected, graph, workFilter]);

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
      <div className="mb-2 flex items-center gap-4">
        <label className="text-sm text-slate-400">Work</label>
        <select
          value={workFilter}
          onChange={(e) => setWorkFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-1.5 text-sm text-slate-200"
        >
          {WORK_OPTIONS.map((opt) => (
            <option key={opt.value || "all"} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      </div>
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

