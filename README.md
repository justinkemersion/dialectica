# Dialectica – Republic Knowledge Graph

## Overview

**Dialectica** turns Plato’s *Republic* into an interactive knowledge graph.  
It extracts concepts, persons, locations, and argumentative relations from the text
and visualizes them as an explorable network: you can click on a node, see how it
connects to others, and jump into supporting passages.

The project is designed for a **solo scholar** running locally, but the data model,
API, and frontend are structured so they can later grow into a multi-user,
enterprise-grade tool.

## High-level architecture

- **Source text**: Markdown chapters in `data/republic_chapters/Book_XX.md`.
- **Processor (Python)** – `processor/`
  - Chunks the text and calls an LLM (via `instructor`) to extract:
    - `Node`s (Concept / Person / Location)
    - `Edge`s between nodes (e.g. “argues against”, “defines”)
    - Supporting `Passage`s from the text
  - Merges chunk-level results into a single `Graph`.
  - Writes `visualizer/public/graph_data.json`.
  - Optionally indexes the graph into a local **SQLite** database.
- **API (FastAPI)** – `processor/api.py`
  - Serves JSON endpoints for:
    - graph overview (`/graph/overview`)
    - node detail (`/nodes/{id}`)
    - search (`/search`)
    - local subgraphs (`/graph/subgraph`)
  - Reads primarily from SQLite, with a fallback to `graph_data.json`.
- **Visualizer (Next.js)** – `visualizer/`
  - Next.js (App Router) + React + Tailwind CSS.
  - Uses `react-force-graph-2d` for the network view.
  - Loads an initial graph and enriches interactions via the API when available.

For the canonical schema and intended directory layout, see `dialectica_spec.md`.

## Repository layout

- `dialectica_spec.md` – project spec (schema, stack, and structure).
- `data/republic_chapters/` – Markdown of the ten books of the *Republic*.
- `processor/`
  - `schema.py` – Pydantic models: `Node`, `Edge`, `Passage`, `Graph`.
  - `extractor.py` – text chunking, LLM calls, and merging helpers.
  - `main.py` – ETL orchestrator; produces `graph_data.json` and optionally SQLite.
  - `storage.py` – SQLite schema and upsert helpers.
  - `api.py` – FastAPI app exposing the graph/search API.
  - `requirements.txt` – Python dependencies.
  - `tests_etl_smoke.py` – simple ETL smoke test.
- `visualizer/`
  - `public/graph_data.json` – graph data consumed by the frontend.
  - `src/app/page.tsx` – main page (graph + sidebar layout).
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

- Read `data/republic_chapters/Book_*.md`.
- Generate `visualizer/public/graph_data.json`.
- Create and populate `processor/dialectica.db` (SQLite) by default.

You can disable SQLite if desired:

```bash
python -m processor.main --no-sqlite
```

### 3. Run the API

Start the FastAPI app with uvicorn:

```bash
cd processor
uvicorn processor.api:app --reload --port 8000
```

Key endpoints:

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

1. Update or replace the Markdown in `data/republic_chapters/`.
2. Re-run the ETL:
   - `python -m processor.main --verbose`
3. Optionally re-start the API (if schema or DB changed).
4. Refresh the Next.js app:
   - the graph view and sidebar will reflect the new `graph_data.json` and API responses.

## Notes and future directions

- The graph schema is intentionally generic; you can extend it to other texts
  (Aristotle, Kant, etc.) by reusing the ETL with different source corpora.
- The SQLite layer and FastAPI surface are designed to be swappable for
  Postgres/pgvector or a dedicated vector DB in a more “enterprise” deployment.
- Multi-user features (auth, shared annotations, saved views) can be layered on
  top of the existing API and frontend without changing the core data model.

