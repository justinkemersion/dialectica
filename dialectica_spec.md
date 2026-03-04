# Project Dialectica: Socratic Knowledge Graph Visualizer

## 1. Project Overview
**Goal:** Build a web application that visualizes the philosophical arguments, characters, and concepts of Plato's *The Republic* as an interactive network graph.
**Input:** Existing Markdown files (split by chapter) located in a local `data/` directory.
**Output:** A React-based single-page application displaying a force-directed graph where users can explore connections between ideas.

## 2. Technical Stack & Constraints

### Backend / Data Processing (ETL + API)
*   **Language:** Python 3.10+
*   **Core Libraries:** `instructor` (patched with OpenAI SDK) for structured data extraction, `pydantic` for defining the Graph Schema.
*   **LLM Provider:** OpenRouter, Groq, or OpenAI (User will provide API Key in `.env`).
*   **Persistence:** Optional local **SQLite** database for nodes, edges, passages, and embeddings.
*   **Web API:** `FastAPI` application exposing graph overview, node detail, search, and subgraph endpoints.
*   **Primary Artifact:** A consolidated `graph_data.json` file consumed directly by the frontend (with the API as an enhancement layer).

### Frontend / Visualization
*   **Framework:** Next.js (App Router) + TypeScript.
*   **Styling:** Tailwind CSS.
*   **Visualization Library:** `react-force-graph-2d` or `react-force-graph-3d`.
*   **Design Aesthetic:** Dark mode, "Glassmorphism" UI, academic/sophisticated typography.

### Hardware Constraints
*   **Local Machine:** Low-spec. All heavy LLM processing must occur via API.
*   **Rendering:** Client-side (browser).

---

## 3. Data Structure (The Schema)

We need to extract a Knowledge Graph from the text. The Python script must strictly adhere to this schema:

**Node Type:**
*   `Concept` (e.g., "Justice", "The Cave")
*   `Person` (e.g., "Socrates", "Thrasymachus")
*   `Location` (e.g., "The Piraeus")

**Entity: Node**
*   `id`: unique string (snake_case name)
*   `label`: Display name (string)
*   `type`: Node Type (enum)
*   `description`: A 1-sentence summary of this node in the context of the book.

**Entity: Edge**
*   `source`: ID of the source node
*   `target`: ID of the target node
*   `relationship`: Short verb phrase (e.g., "argues against", "defines", "is analogous to")
*   `context`: A brief quote or explanation of why this connection exists.

---

## 4. Directory Structure

```text
dialectica/
├── dialectica_spec.md        # This file
├── data/                     # (User provided) Markdown files of chapters
├── processor/                # Python ETL logic
│   ├── main.py               # Orchestrator script
│   ├── extractor.py          # LLM interaction logic
│   ├── schema.py             # Pydantic models
│   ├── requirements.txt
│   └── .env                  # API Keys
└── visualizer/               # Next.js Frontend
    ├── public/
    │   └── graph_data.json   # Output from processor
    ├── src/
    │   ├── components/
    │   │   ├── SocraticGraph.tsx
    │   │   └── Sidebar.tsx
    │   └── app/
    │       └── page.tsx
    └── package.json
