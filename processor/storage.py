from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable

from .schema import Edge, Graph, Node, Passage


def _connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str | Path) -> None:
    """
    Initialize the SQLite schema for nodes, edges, passages, and embeddings.
    """

    path = Path(db_path)
    with _connect(path) as conn:
        cur = conn.cursor()

        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS nodes (
                id TEXT PRIMARY KEY,
                label TEXT NOT NULL,
                type TEXT NOT NULL,
                description TEXT NOT NULL,
                work TEXT
            );

            CREATE TABLE IF NOT EXISTS edges (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                target TEXT NOT NULL,
                relationship TEXT NOT NULL,
                context TEXT NOT NULL,
                FOREIGN KEY (source) REFERENCES nodes(id) ON DELETE CASCADE,
                FOREIGN KEY (target) REFERENCES nodes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS passages (
                id TEXT PRIMARY KEY,
                work TEXT NOT NULL DEFAULT 'plato/republic',
                book INTEGER NOT NULL,
                chapter TEXT,
                start_offset INTEGER NOT NULL,
                end_offset INTEGER NOT NULL,
                text TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS passage_nodes (
                passage_id TEXT NOT NULL,
                node_id TEXT NOT NULL,
                PRIMARY KEY (passage_id, node_id),
                FOREIGN KEY (passage_id) REFERENCES passages(id) ON DELETE CASCADE,
                FOREIGN KEY (node_id) REFERENCES nodes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS passage_edges (
                passage_id TEXT NOT NULL,
                edge_id TEXT NOT NULL,
                PRIMARY KEY (passage_id, edge_id),
                FOREIGN KEY (passage_id) REFERENCES passages(id) ON DELETE CASCADE,
                FOREIGN KEY (edge_id) REFERENCES edges(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS node_embeddings (
                node_id TEXT PRIMARY KEY,
                vector BLOB,
                FOREIGN KEY (node_id) REFERENCES nodes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS passage_embeddings (
                passage_id TEXT PRIMARY KEY,
                vector BLOB,
                FOREIGN KEY (passage_id) REFERENCES passages(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_nodes_type ON nodes(type);
            CREATE INDEX IF NOT EXISTS idx_nodes_label ON nodes(label);
            CREATE INDEX IF NOT EXISTS idx_nodes_work ON nodes(work);
            CREATE INDEX IF NOT EXISTS idx_passages_work ON passages(work);
            CREATE INDEX IF NOT EXISTS idx_passages_book_chapter ON passages(book, chapter);
            """
        )
        # Migration: add work column to existing tables that don't have it
        for alter_sql in (
            "ALTER TABLE nodes ADD COLUMN work TEXT;",
            "ALTER TABLE passages ADD COLUMN work TEXT DEFAULT 'plato/republic';",
        ):
            try:
                cur.execute(alter_sql)
            except sqlite3.OperationalError as e:
                if "duplicate column" not in str(e).lower():
                    raise
        cur.execute("UPDATE passages SET work = 'plato/republic' WHERE work IS NULL;")


def _edge_id(edge: Edge) -> str:
    """
    Ensure that an edge has a stable identifier.
    """

    if edge.id:
        return edge.id
    return f"{edge.source}__{edge.relationship.strip().replace(' ', '_')}__{edge.target}"


def upsert_graph(graph: Graph, db_path: str | Path) -> None:
    """
    Insert or replace all nodes, edges, and passages from a Graph into SQLite.
    Existing rows with the same primary keys will be replaced.
    """

    path = Path(db_path)
    with _connect(path) as conn:
        cur = conn.cursor()

        node_rows = [
            (n.id, n.label, n.type.value, n.description, getattr(n, "work", None))
            for n in graph.nodes
        ]
        cur.executemany(
            """
            INSERT OR REPLACE INTO nodes (id, label, type, description, work)
            VALUES (?, ?, ?, ?, ?);
            """,
            node_rows,
        )

        edge_rows = []
        for e in graph.edges:
            eid = _edge_id(e)
            edge_rows.append((eid, e.source, e.target, e.relationship, e.context))
        cur.executemany(
            """
            INSERT OR REPLACE INTO edges (id, source, target, relationship, context)
            VALUES (?, ?, ?, ?, ?);
            """,
            edge_rows,
        )

        passage_rows = [
            (p.id, getattr(p, "work", "plato/republic"), p.book, p.chapter, p.start_offset, p.end_offset, p.text)
            for p in graph.passages
        ]
        cur.executemany(
            """
            INSERT OR REPLACE INTO passages (id, work, book, chapter, start_offset, end_offset, text)
            VALUES (?, ?, ?, ?, ?, ?, ?);
            """,
            passage_rows,
        )

        passage_node_rows = []
        passage_edge_rows = []
        for p in graph.passages:
            for node_id in p.node_ids:
                passage_node_rows.append((p.id, node_id))
            for edge_id in p.edge_ids:
                passage_edge_rows.append((p.id, edge_id))

        if passage_node_rows:
            cur.executemany(
                """
                INSERT OR IGNORE INTO passage_nodes (passage_id, node_id)
                VALUES (?, ?);
                """,
                passage_node_rows,
            )

        if passage_edge_rows:
            cur.executemany(
                """
                INSERT OR IGNORE INTO passage_edges (passage_id, edge_id)
                VALUES (?, ?);
                """,
                passage_edge_rows,
            )

