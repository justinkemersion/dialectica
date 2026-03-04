# Dialectica – Republic Knowledge Graph

## Overview

**Dialectica** turns Plato’s *Republic* into an interactive knowledge graph.  
It extracts concepts, persons, locations, and argumentative relations from the text
and visualizes them as an explorable network: you can click on a node, see how it
connects to others, and jump into supporting passages.

The project supports **incremental ETL** (add books or new works without re-processing
everything) and a **work namespace** (`plato/republic`, `plato/symposium`, etc.) so
multiple texts can live in one graph. It is designed for a **solo scholar** running
locally, with a data model and API that can grow into multi-user or multi-work deployments.

## Process at a glance

| Step | What you do | Result |
|------|-------------|--------|
| **1. Full ETL** | `python -m processor.main --verbose` | Process all books in `data/works/plato/republic/`, write `graph_data.json` and SQLite. |
| **2. Incremental (add books)** | `python -m processor.main --incremental --books 3 4 --verbose` | Load existing graph, process only Book 3 & 4, merge and save. |
| **3. Add another work** | `python -m processor.main --incremental --data-dir data/works/plato/symposium --work plato/symposium` | Load existing graph, process only that directory, merge and save. |
| **4. API + UI** | Start API (port 8000) and visualizer (port 3000); use “Work” dropdown to filter by `plato/republic` (or “All works”). | Explore the graph and filter by work. |

Details for each step are in **Getting started** and **ETL process** below.

## High-level architecture

- **Source text**: Markdown chapters under `data/works/<author>/<work>/Book_XX.md` (e.g. `data/works/plato/republic/Book_01.md`). Legacy path `data/republic_chapters/` is still supported if you pass `--data-dir` explicitly.
- **Processor (Python)** – `processor/`
  - Chunks the text and calls an LLM (via `instructor`) to extract:
    - `Node`s (Concept / Person / Location), optionally tagged with `work`
    - `Edge`s between nodes (e.g. “argues against”, “defines”)
    - Supporting `Passage`s from the text, each tagged with `work`
  - Merges chunk-level results into a single `Graph`; supports **incremental** merge into an existing graph.
  - Writes `visualizer/public/graph_data.json`.
  - Optionally indexes the graph into a local **SQLite** database (with `work` on nodes and passages).
- **API (FastAPI)** – `processor/api.py`
  - Serves JSON endpoints for graph overview, node detail, search, and subgraph.
  - All relevant endpoints accept an optional `?work=plato/republic` (or other namespace) to filter by work.
  - Reads primarily from SQLite, with a fallback to `graph_data.json`.
- **Visualizer (Next.js)** – `visualizer/`
  - Next.js (App Router) + React + Tailwind CSS; **Work** dropdown to filter by work.
  - Uses `react-force-graph-2d` for the network view.
  - Loads an initial graph and enriches interactions via the API when available.

For the canonical schema and intended directory layout, see `dialectica_spec.md`.

## Repository layout

- `dialectica_spec.md` – project spec (schema, stack, and structure).
- `data/`
  - `works/plato/republic/` – canonical location for *Republic* markdown (`Book_01.md` … `Book_10.md`).
  - `republic_chapters/` – legacy location; use `--data-dir data/republic_chapters` if needed.
- `processor/`
  - `schema.py` – Pydantic models: `Node`, `Edge`, `Passage`, `Graph` (with optional `work` on nodes, `work` on passages).
  - `extractor.py` – text chunking, LLM calls, merge helpers, and `merge_graph_with_extractions` for incremental runs.
  - `main.py` – ETL orchestrator; `--incremental`, `--books`, `--work`, `--data-dir`; produces `graph_data.json` and optionally SQLite.
  - `storage.py` – SQLite schema (including `work` on nodes/passages) and upsert helpers.
  - `api.py` – FastAPI app; graph/search/subgraph endpoints with optional `work` filter.
  - `requirements.txt` – Python dependencies.
  - `tests_etl_smoke.py` – simple ETL smoke test.
- `visualizer/`
  - `public/graph_data.json` – graph data consumed by the frontend.
  - `src/app/page.tsx` – main page with Work filter, graph + sidebar layout.
  - `src/app/layout.tsx`, `src/app/globals.css` – app shell and global styles.
  - `src/components/SocraticGraph.tsx` – force-directed graph visualizer.
  - `src/components/Sidebar.tsx` – search, filters, and node detail pane.
  - `package.json`, `tailwind.config.ts`, `tsconfig.json`, `next.config.mjs`, `postcss.config.mjs`.

## Getting started

### Prerequisites

- Python **3.10+**
- Node.js **18+** and npm
- An API key for an OpenAI-compatible provider (OpenAI, Groq, OpenRouter, etc.).

### 1. Set up the Python processor

From the project root:

```bash
cd processor
python -m venv .venv
source .venv/bin/activate  # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Configure your environment (for example):

```bash
export OPENAI_API_KEY="sk-..."
# Optionally:
export DIALECTICA_MODEL="gpt-4.1-mini"
```

You can also create a `.env` in `processor/` for your own workflow; it is not
committed to git.

### 2. Run the ETL

From the project root (or within `processor/`):

```bash
python -m processor.main --verbose
```

This will:

- Read `data/works/plato/republic/Book_*.md` (default data directory).
- Tag all passages and nodes with the work namespace `plato/republic`.
- Generate `visualizer/public/graph_data.json`.
- Create and populate `processor/dialectica.db` (SQLite) by default.

**ETL process options:**

| Option | Purpose |
|--------|--------|
| `--data-dir PATH` | Directory containing `Book_*.md` (default: `data/works/plato/republic`). |
| `--work NAME` | Work namespace, e.g. `plato/republic` (default: `plato/republic`). |
| `--incremental` | Load existing graph from `--output-json`, run extraction on the selected books/dir, merge results, then save. Use to add books or a new work without re-processing everything. |
| `--books N [N ...]` | Process only these book numbers (e.g. `--books 1 2 3`). Ignored if not provided. |
| `--output-json PATH` | Where to write the graph JSON (default: `visualizer/public/graph_data.json`). |
| `--no-sqlite` | Skip SQLite; only write the JSON file. |

**Examples:**

```bash
# Full run (all books in default data dir)
python -m processor.main --verbose

# Incremental: add only Book 3 and 4 to an existing graph
python -m processor.main --incremental --books 3 4 --verbose

# Incremental: add a second work (e.g. Symposium) — put its files in data/works/plato/symposium/
python -m processor.main --incremental --data-dir data/works/plato/symposium --work plato/symposium --verbose

# JSON only, no SQLite
python -m processor.main --no-sqlite
```

### 3. Run the API

Start the FastAPI app with uvicorn:

```bash
cd processor
uvicorn processor.api:app --reload --port 8000
```

Key endpoints (all support optional `?work=plato/republic` to filter by work):

- `GET /graph/overview`
- `GET /nodes/{id}`
- `GET /search?q=justice&typeFilter=Concept`
- `GET /graph/subgraph?center=justice&radius=2`

### 4. Run the visualizer

In a separate terminal:

```bash
cd visualizer
npm install
npm run dev
```

By default, the frontend:

- Attempts to call the API at `http://localhost:8000`:
  - configurable via `NEXT_PUBLIC_DIALECTICA_API_URL`.
- Falls back to loading `/graph_data.json` directly from `public/` if the API
  is not reachable.

Open the URL that Next.js prints (typically `http://localhost:3000`) to explore
the graph.

## Typical workflow

1. **Edit source text** in `data/works/plato/republic/` (or your `--data-dir`).
2. **Run the ETL**:
   - Full: `python -m processor.main --verbose`
   - Incremental (only some books): `python -m processor.main --incremental --books 3 4 --verbose`
   - Add another work: `python -m processor.main --incremental --data-dir data/works/plato/symposium --work plato/symposium --verbose`
3. **Restart the API** if the schema or DB changed.
4. **Refresh the Next.js app**; use the **Work** dropdown to filter by work (e.g. “Plato: Republic” or “All works”).

## Notes and future directions

- The graph schema is intentionally generic; you can extend it to other texts
  (Aristotle, Kant, etc.) by reusing the ETL with different source corpora.
- The SQLite layer and FastAPI surface are designed to be swappable for
  Postgres/pgvector or a dedicated vector DB in a more “enterprise” deployment.
- Multi-user features (auth, shared annotations, saved views) can be layered on
  top of the existing API and frontend without changing the core data model.

