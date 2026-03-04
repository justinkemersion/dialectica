"use client";

import { useMemo } from "react";
import type { GraphNode } from "./SocraticGraph";

export interface PassageSnippet {
  id: string;
  book: number;
  chapter?: string | null;
  text: string;
}

export interface NodeDetail {
  node: GraphNode;
  description: string;
  edges: { source: string; target: string; relationship: string }[];
  passages: PassageSnippet[];
}

interface SidebarProps {
  nodes: GraphNode[];
  selected: GraphNode | null;
  detail: NodeDetail | null;
  onSelectNode: (nodeId: string) => void;
  onToggleType: (type: GraphNode["type"]) => void;
  hiddenTypes: Set<GraphNode["type"]>;
}

export function Sidebar({
  nodes,
  selected,
  detail,
  onSelectNode,
  onToggleType,
  hiddenTypes
}: SidebarProps) {
  const concepts = useMemo(
    () =>
      nodes
        .filter((n) => n.type === "Concept")
        .slice(0, 20)
        .sort((a, b) => a.label.localeCompare(b.label)),
    [nodes]
  );

  return (
    <aside className="flex h-full w-full max-w-md flex-col gap-4 rounded-2xl bg-surface/80 p-4 shadow-glass backdrop-blur-xl">
      <header>
        <h1 className="text-lg font-semibold tracking-tight text-slate-50">
          Dialectica
        </h1>
        <p className="mt-1 text-xs text-slate-400">
          Explore the argumentative structure and concepts of Plato&apos;s
          <span className="italic"> Republic</span>.
        </p>
      </header>

      <section className="space-y-2">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
          Node types
        </h2>
        <div className="flex flex-wrap gap-2 text-xs">
          {(["Concept", "Person", "Location"] as const).map((t) => (
            <button
              key={t}
              onClick={() => onToggleType(t)}
              className={`rounded-full px-3 py-1 ${
                hiddenTypes.has(t)
                  ? "bg-slate-800/70 text-slate-500"
                  : t === "Concept"
                    ? "bg-sky-500/20 text-sky-300"
                    : t === "Person"
                      ? "bg-violet-500/20 text-violet-300"
                      : "bg-amber-500/20 text-amber-300"
              } text-[11px] font-medium backdrop-blur`}
            >
              {t}
            </button>
          ))}
        </div>
      </section>

      <section className="space-y-2">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
          Key concepts
        </h2>
        <div className="grid max-h-40 grid-cols-2 gap-1 overflow-y-auto pr-1 text-xs">
          {concepts.map((c) => (
            <button
              key={c.id}
              onClick={() => onSelectNode(c.id)}
              className={`truncate rounded-md px-2 py-1 text-left ${
                selected?.id === c.id
                  ? "bg-sky-500/30 text-sky-50"
                  : "bg-slate-900/50 text-slate-200 hover:bg-slate-800/80"
              }`}
            >
              {c.label}
            </button>
          ))}
          {concepts.length === 0 && (
            <p className="col-span-2 text-[11px] text-slate-500">
              Once the ETL has generated graph_data.json, prominent concepts will
              appear here.
            </p>
          )}
        </div>
      </section>

      <section className="flex-1 overflow-y-auto rounded-xl border border-slate-800/60 bg-slate-950/60 p-3 text-xs">
        {detail && selected ? (
          <NodeDetailView detail={detail} />
        ) : (
          <div className="space-y-2 text-slate-400">
            <p className="text-[11px] uppercase tracking-wide text-slate-500">
              No node selected
            </p>
            <p>
              Click a node in the graph or pick a concept above to see its
              description, relationships, and supporting passages.
            </p>
          </div>
        )}
      </section>
    </aside>
  );
}

function NodeDetailView({ detail }: { detail: NodeDetail }) {
  const { node, description, edges, passages } = detail;

  return (
    <div className="space-y-3">
      <div>
        <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
          Focus
        </p>
        <h2 className="text-sm font-semibold text-slate-50">
          {node.label}
          <span className="ml-2 rounded-full border border-slate-700/80 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-slate-400">
            {node.type}
          </span>
        </h2>
        <p className="mt-1 text-xs text-slate-300">{description}</p>
      </div>

      {edges.length > 0 && (
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Relationships
          </p>
          <ul className="mt-1 space-y-1">
            {edges.slice(0, 12).map((e, idx) => (
              <li key={`${e.source}-${e.target}-${idx}`} className="text-[11px]">
                <span className="text-slate-400">{e.source}</span>
                <span className="mx-1 text-slate-500">
                  {e.relationship}
                </span>
                <span className="text-slate-400">{e.target}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {passages.length > 0 && (
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Passages
          </p>
          <div className="mt-1 space-y-2">
            {passages.slice(0, 5).map((p) => (
              <figure
                key={p.id}
                className="rounded-lg bg-slate-900/70 p-2 text-[11px] text-slate-200"
              >
                <blockquote className="line-clamp-5 whitespace-pre-wrap">
                  {p.text}
                </blockquote>
                <figcaption className="mt-1 text-[10px] text-slate-500">
                  Book {p.book}
                  {p.chapter ? ` · ${p.chapter}` : ""}
                </figcaption>
              </figure>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

