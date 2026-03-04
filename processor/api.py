from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from .schema import Graph, NodeType


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


ROOT = _project_root()
DEFAULT_DB_PATH = ROOT / "processor" / "dialectica.db"
DEFAULT_GRAPH_JSON = ROOT / "visualizer" / "public" / "graph_data.json"

DB_PATH = Path(os.getenv("DIALECTICA_DB_PATH", DEFAULT_DB_PATH))
GRAPH_JSON_PATH = Path(os.getenv("DIALECTICA_GRAPH_JSON", DEFAULT_GRAPH_JSON))


def _connect() -> Optional[sqlite3.Connection]:
    if DB_PATH.exists():
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn
    return None


def _load_graph_json() -> Optional[Graph]:
    if not GRAPH_JSON_PATH.exists():
        return None
    raw = GRAPH_JSON_PATH.read_text(encoding="utf-8")
    return Graph.model_validate_json(raw)


class NodeOverview(BaseModel):
    id: str
    label: str
    type: NodeType


class EdgeOverview(BaseModel):
    source: str
    target: str
    relationship: str


class GraphOverviewResponse(BaseModel):
    nodes: List[NodeOverview]
    edges: List[EdgeOverview]


class PassageSnippet(BaseModel):
    id: str
    book: int
    chapter: Optional[str]
    text: str


class NodeDetailResponse(BaseModel):
    node: NodeOverview
    description: str
    edges: List[EdgeOverview]
    passages: List[PassageSnippet]


class SearchResult(BaseModel):
    id: str
    label: str
    type: NodeType
    score: float


class SubgraphResponse(BaseModel):
    center: str
    nodes: List[NodeOverview]
    edges: List[EdgeOverview]


app = FastAPI(title="Dialectica API", version="0.1.0")


@app.get("/graph/overview", response_model=GraphOverviewResponse)
def graph_overview(
    limit_nodes: int = Query(500, ge=1, le=5000),
    work: Optional[str] = Query(None, description="Filter by work namespace (e.g. plato/republic)."),
):
    """
    Return a light-weight overview of the graph for initial visualization.
    """

    conn = _connect()
    if conn is None:
        graph = _load_graph_json()
        if graph is None:
            raise HTTPException(status_code=500, detail="No graph data available.")
        if work:
            matching = [
                n for n in graph.nodes
                if getattr(n, "work", None) is None or getattr(n, "work") == work
            ]
            nodes = [
                NodeOverview(id=n.id, label=n.label, type=n.type)
                for n in matching[:limit_nodes]
            ]
            node_ids = {n.id for n in nodes}
            edges = [
                EdgeOverview(source=e.source, target=e.target, relationship=e.relationship)
                for e in graph.edges
                if e.source in node_ids and e.target in node_ids
            ]
        else:
            nodes = [
                NodeOverview(id=n.id, label=n.label, type=n.type)
                for n in graph.nodes[:limit_nodes]
            ]
            edges = [
                EdgeOverview(source=e.source, target=e.target, relationship=e.relationship)
                for e in graph.edges
            ]
        return GraphOverviewResponse(nodes=nodes, edges=edges)

    with conn:
        cur = conn.cursor()
        if work:
            cur.execute(
                """
                SELECT id, label, type FROM nodes
                WHERE work IS NULL OR work = ?
                ORDER BY id LIMIT ?;
                """,
                (work, limit_nodes),
            )
        else:
            cur.execute(
                """
                SELECT id, label, type FROM nodes
                ORDER BY id LIMIT ?;
                """,
                (limit_nodes,),
            )
        node_rows = cur.fetchall()
        node_ids = {row["id"] for row in node_rows}

        if node_ids and work:
            placeholders = ",".join("?" for _ in node_ids)
            cur.execute(
                f"""
                SELECT source, target, relationship FROM edges
                WHERE source IN ({placeholders}) AND target IN ({placeholders});
                """,
                tuple(node_ids) * 2,
            )
        else:
            cur.execute(
                """
                SELECT source, target, relationship FROM edges;
                """
            )
        edge_rows = cur.fetchall()

    nodes = [
        NodeOverview(id=row["id"], label=row["label"], type=NodeType(row["type"]))
        for row in node_rows
    ]
    edges = [
        EdgeOverview(
            source=row["source"],
            target=row["target"],
            relationship=row["relationship"],
        )
        for row in edge_rows
    ]
    return GraphOverviewResponse(nodes=nodes, edges=edges)


@app.get("/nodes/{node_id}", response_model=NodeDetailResponse)
def node_detail(
    node_id: str,
    max_passages: int = Query(5, ge=1, le=50),
    work: Optional[str] = Query(None, description="Filter by work namespace."),
):
    """
    Return full details for a single node, including related edges and key passages.
    """

    conn = _connect()
    if conn is None:
        graph = _load_graph_json()
        if graph is None:
            raise HTTPException(status_code=500, detail="No graph data available.")
        node_map = {n.id: n for n in graph.nodes}
        node = node_map.get(node_id)
        if node is None:
            raise HTTPException(status_code=404, detail="Node not found.")
        edges = [
            EdgeOverview(source=e.source, target=e.target, relationship=e.relationship)
            for e in graph.edges
            if e.source == node_id or e.target == node_id
        ]
        # naive selection of first N passages mentioning this node
        snippets: List[PassageSnippet] = []
        for p in graph.passages:
            if work and getattr(p, "work", "plato/republic") != work:
                continue
            if node_id in p.node_ids:
                snippets.append(
                    PassageSnippet(
                        id=p.id,
                        book=p.book,
                        chapter=p.chapter,
                        text=p.text,
                    )
                )
                if len(snippets) >= max_passages:
                    break
        return NodeDetailResponse(
            node=NodeOverview(id=node.id, label=node.label, type=node.type),
            description=node.description,
            edges=edges,
            passages=snippets,
        )

    with conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, label, type, description
            FROM nodes
            WHERE id = ?;
            """,
            (node_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Node not found.")

        cur.execute(
            """
            SELECT source, target, relationship
            FROM edges
            WHERE source = ? OR target = ?;
            """,
            (node_id, node_id),
        )
        edge_rows = cur.fetchall()

        if work:
            cur.execute(
                """
                SELECT p.id, p.book, p.chapter, p.text
                FROM passages p
                JOIN passage_nodes pn ON pn.passage_id = p.id
                WHERE pn.node_id = ? AND (p.work = ? OR p.work IS NULL)
                ORDER BY p.book, p.chapter
                LIMIT ?;
                """,
                (node_id, work, max_passages),
            )
        else:
            cur.execute(
                """
                SELECT p.id, p.book, p.chapter, p.text
                FROM passages p
                JOIN passage_nodes pn ON pn.passage_id = p.id
                WHERE pn.node_id = ?
                ORDER BY p.book, p.chapter
                LIMIT ?;
                """,
                (node_id, max_passages),
            )
        passage_rows = cur.fetchall()

    node = NodeOverview(
        id=row["id"],
        label=row["label"],
        type=NodeType(row["type"]),
    )
    edges = [
        EdgeOverview(
            source=e["source"],
            target=e["target"],
            relationship=e["relationship"],
        )
        for e in edge_rows
    ]
    passages = [
        PassageSnippet(
            id=p["id"],
            book=p["book"],
            chapter=p["chapter"],
            text=p["text"],
        )
        for p in passage_rows
    ]
    return NodeDetailResponse(
        node=node,
        description=row["description"],
        edges=edges,
        passages=passages,
    )


@app.get("/search", response_model=List[SearchResult])
def search(
    q: str = Query(..., min_length=1),
    type: Optional[NodeType] = Query(None, alias="typeFilter"),
    limit: int = Query(25, ge=1, le=100),
    work: Optional[str] = Query(None, description="Filter by work namespace."),
):
    """
    Lightweight search over node labels and descriptions.
    """

    conn = _connect()
    if conn is None:
        graph = _load_graph_json()
        if graph is None:
            raise HTTPException(status_code=500, detail="No graph data available.")
        q_lower = q.lower()
        results: List[SearchResult] = []
        for n in graph.nodes:
            if work is not None and getattr(n, "work", None) not in (None, work):
                continue
            if type is not None and n.type != type:
                continue
            haystack = f"{n.label} {n.description}".lower()
            if q_lower in haystack:
                score = haystack.count(q_lower)
                results.append(
                    SearchResult(
                        id=n.id,
                        label=n.label,
                        type=n.type,
                        score=float(score),
                    )
                )
        results.sort(key=lambda r: r.score, reverse=True)
        return results[:limit]

    with conn:
        cur = conn.cursor()
        base_query = """
            SELECT id, label, type, description
            FROM nodes
            WHERE (label LIKE ? OR description LIKE ?)
        """
        params: list[object] = [f"%{q}%", f"%{q}%"]
        if type is not None:
            base_query += " AND type = ?"
            params.append(type.value)
        if work is not None:
            base_query += " AND (work IS NULL OR work = ?)"
            params.append(work)
        base_query += " ORDER BY label LIMIT ?"
        params.append(limit)

        cur.execute(base_query, params)
        rows = cur.fetchall()

    results = [
        SearchResult(
            id=row["id"],
            label=row["label"],
            type=NodeType(row["type"]),
            score=1.0,
        )
        for row in rows
    ]
    return results


@app.get("/graph/subgraph", response_model=SubgraphResponse)
def subgraph(
    center: str = Query(..., description="Center node ID"),
    radius: int = Query(1, ge=1, le=3),
    work: Optional[str] = Query(None, description="Filter by work namespace."),
):
    """
    Return a small neighborhood around a center node.
    """

    conn = _connect()
    if conn is None:
        graph = _load_graph_json()
        if graph is None:
            raise HTTPException(status_code=500, detail="No graph data available.")
        node_map = {n.id: n for n in graph.nodes}
        if center not in node_map:
            raise HTTPException(status_code=404, detail="Center node not found.")
        if work is not None:
            c = node_map[center]
            if getattr(c, "work", None) not in (None, work):
                raise HTTPException(status_code=404, detail="Center node not found in this work.")

        def node_in_work(nid: str) -> bool:
            if work is None:
                return True
            n = node_map.get(nid)
            return n is not None and getattr(n, "work", None) in (None, work)

        current_layer = {center}
        visited = {center}
        edges: List[EdgeOverview] = []

        for _ in range(radius):
            next_layer: set[str] = set()
            for e in graph.edges:
                if e.source in current_layer or e.target in current_layer:
                    if not node_in_work(e.source) or not node_in_work(e.target):
                        continue
                    edges.append(
                        EdgeOverview(
                            source=e.source,
                            target=e.target,
                            relationship=e.relationship,
                        )
                    )
                    for nid in (e.source, e.target):
                        if nid not in visited and node_in_work(nid):
                            next_layer.add(nid)
                            visited.add(nid)
            current_layer = next_layer

        nodes = [
            NodeOverview(id=n.id, label=n.label, type=n.type)
            for n_id, n in node_map.items()
            if n_id in visited
        ]
        return SubgraphResponse(center=center, nodes=nodes, edges=edges)

    with conn:
        cur = conn.cursor()
        if work is not None:
            cur.execute(
                "SELECT id, label, type FROM nodes WHERE id = ? AND (work IS NULL OR work = ?);",
                (center, work),
            )
        else:
            cur.execute(
                "SELECT id, label, type FROM nodes WHERE id = ?;",
                (center,),
            )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Center node not found.")

        visited = {center}
        frontier = {center}
        edges: list[tuple[str, str, str]] = []

        for _ in range(radius):
            if not frontier:
                break
            placeholders = ",".join("?" for _ in frontier)
            cur.execute(
                f"""
                SELECT source, target, relationship
                FROM edges
                WHERE source IN ({placeholders}) OR target IN ({placeholders});
                """,
                tuple(frontier) * 2,
            )
            rows = cur.fetchall()
            next_frontier: set[str] = set()
            for e in rows:
                edges.append((e["source"], e["target"], e["relationship"]))
                for nid in (e["source"], e["target"]):
                    if nid not in visited:
                        visited.add(nid)
                        next_frontier.add(nid)
            frontier = next_frontier

        placeholders = ",".join("?" for _ in visited)
        if work is not None:
            cur.execute(
                f"""
                SELECT id, label, type FROM nodes
                WHERE id IN ({placeholders}) AND (work IS NULL OR work = ?);
                """,
                tuple(visited) + (work,),
            )
        else:
            cur.execute(
                f"""
                SELECT id, label, type FROM nodes WHERE id IN ({placeholders});
                """,
                tuple(visited),
            )
        node_rows = cur.fetchall()
        allowed_ids = {r["id"] for r in node_rows}
        if work is not None:
            edges = [(s, t, r) for s, t, r in edges if s in allowed_ids and t in allowed_ids]

    nodes = [
        NodeOverview(
            id=n["id"],
            label=n["label"],
            type=NodeType(n["type"]),
        )
        for n in node_rows
    ]
    edge_overviews = [
        EdgeOverview(source=s, target=t, relationship=r) for s, t, r in edges
    ]
    return SubgraphResponse(center=center, nodes=nodes, edges=edge_overviews)

