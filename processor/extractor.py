from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, List, Optional

import instructor
from openai import OpenAI
from pydantic import BaseModel, Field, model_validator

from .schema import Edge, Graph, Node, Passage, NodeType


@dataclass
class TextChunk:
    """
    Represents a contiguous slice of a chapter's text.
    Offsets are character-based from the beginning of the file.
    """

    book: int
    chapter: str
    start_offset: int
    end_offset: int
    text: str


class ChunkExtraction(BaseModel):
    """
    Structured extraction for a single chunk of text.
    """

    nodes: List[Node] = Field(default_factory=list)
    edges: List[Edge] = Field(default_factory=list)
    passages: List[Passage] = Field(default_factory=list)


class ChunkExtractionRaw(BaseModel):
    """
    Same as ChunkExtraction but edges are raw dicts so we can tolerate
    LLM mistakes (e.g. putting a node object in the edges array).
    """

    nodes: List[Node] = Field(default_factory=list)
    edges: List[Any] = Field(default_factory=list)
    passages: List[Passage] = Field(default_factory=list)

    @model_validator(mode="after")
    def sanitize_edges(self) -> "ChunkExtractionRaw":
        valid_edges: List[dict[str, Any]] = []
        extra_nodes: List[Node] = []
        for item in self.edges:
            if not isinstance(item, dict):
                continue
            if all(k in item for k in ("source", "target", "relationship", "context")):
                valid_edges.append(
                    {
                        "source": item["source"],
                        "target": item["target"],
                        "relationship": item["relationship"],
                        "context": item["context"],
                    }
                )
            elif all(k in item for k in ("label", "type", "description")):
                try:
                    nid = item.get("id") or item.get("source") or (
                        str(item.get("label", "")).lower().replace(" ", "_")
                    )
                    node_type = item["type"]
                    if isinstance(node_type, str):
                        node_type = NodeType(node_type)
                    extra_nodes.append(
                        Node(
                            id=nid,
                            label=str(item["label"]),
                            type=node_type,
                            description=str(item["description"]),
                        )
                    )
                except Exception:
                    pass
        node_by_id = {n.id: n for n in self.nodes}
        for n in extra_nodes:
            if n.id not in node_by_id:
                node_by_id[n.id] = n
        # Mutate in-place so this works both for __init__ and validate_json.
        self.nodes = list(node_by_id.values())
        self.edges = valid_edges
        return self


def _get_client() -> OpenAI:
    """
    Return an OpenAI-compatible client wrapped by instructor for structured outputs.

    This will respect the standard OpenAI environment variables (e.g. OPENAI_API_KEY)
    and any custom base URL / organization configuration the user sets.
    """

    client = OpenAI()
    return instructor.patch(client)  # type: ignore[no-any-return]


def chunk_text(
    book: int,
    chapter: str,
    text: str,
    max_chunk_chars: int = 2000,
) -> List[TextChunk]:
    """
    Split raw chapter text into reasonably sized chunks on paragraph boundaries.
    """

    paragraphs = text.split("\n\n")
    chunks: List[TextChunk] = []
    current_text: List[str] = []
    current_start = 0

    # Track absolute offsets as we walk the original text
    offset = 0
    para_offsets: List[int] = []
    for p in paragraphs:
        para_offsets.append(offset)
        offset += len(p) + 2  # account for the "\n\n" we split on

    for idx, (para, para_start) in enumerate(zip(paragraphs, para_offsets)):
        candidate = ("\n\n".join(current_text + [para])).strip()
        if current_text and len(candidate) > max_chunk_chars:
            text_block = "\n\n".join(current_text).strip()
            end_offset = para_start - 2 if idx > 0 else para_start
            chunks.append(
                TextChunk(
                    book=book,
                    chapter=chapter,
                    start_offset=current_start,
                    end_offset=end_offset,
                    text=text_block,
                )
            )
            current_text = [para]
            current_start = para_start
        else:
            if not current_text:
                current_start = para_start
            current_text.append(para)

    if current_text:
        text_block = "\n\n".join(current_text).strip()
        chunks.append(
            TextChunk(
                book=book,
                chapter=chapter,
                start_offset=current_start,
                end_offset=current_start + len(text_block),
                text=text_block,
            )
        )

    return chunks


def _build_system_prompt() -> str:
    return (
        "You are a scholarly assistant extracting a knowledge graph from "
        "Plato's 'Republic'. Identify key philosophical concepts, persons, "
        "and locations, and connect them with relationships grounded in the text. "
        "Be conservative and avoid speculative nodes or edges that are not "
        "clearly supported by the passage."
    )


def extract_chunk(
    chunk: TextChunk,
    model: Optional[str] = None,
    work: str = "plato/republic",
) -> ChunkExtraction:
    """
    Run a single LLM call via instructor to extract nodes, edges, and passages from a chunk.
    Passages and nodes are tagged with work; passage IDs are prefixed with work to avoid collisions.
    """

    client = _get_client()
    model_name = model or os.getenv("DIALECTICA_MODEL", "gpt-4.1-mini")

    work_prefix = work.replace("/", "_") + "_"
    passage_prefix = f"book_{chunk.book:02d}_{chunk.chapter}_"

    # Use ChunkExtractionRaw so we can tolerate malformed edges (e.g. node objects in edges array).
    raw: ChunkExtractionRaw = client.chat.completions.create(  # type: ignore[assignment]
        model=model_name,
        response_model=ChunkExtractionRaw,
        messages=[
            {
                "role": "system",
                "content": _build_system_prompt(),
            },
            {
                "role": "user",
                "content": (
                    "You will read a passage from Plato's 'Republic' and extract:\n"
                    "1. Nodes (Concept, Person, Location) with a one-sentence description.\n"
                    "2. Edges between nodes, each with a short relationship phrase and brief context.\n"
                    "   Each edge must have exactly: source, target, relationship, context. "
                    "Do not put node objects in the edges array—only edge objects.\n"
                    "3. Supporting passages that ground the most important nodes/edges.\n\n"
                    "Guidelines:\n"
                    f"- Treat this text as coming from Book {chunk.book}, chapter '{chunk.chapter}'.\n"
                    "- Use snake_case IDs for nodes (e.g. 'justice', 'socrates', 'allegory_of_the_cave').\n"
                    "- Prefer re-using obvious canonical names.\n"
                    "- For passages, choose short but representative excerpts (1–4 sentences).\n"
                    "- Provide character offsets relative to the start of the passage text below.\n"
                    f"- Prefix passage IDs with '{passage_prefix}'.\n\n"
                    "Text:\n"
                    f"{chunk.text}"
                ),
            },
        ],
    )

    # Convert sanitized raw edges to Edge models.
    edges = [Edge(**e) for e in raw.edges]

    # Tag passages with work and prefix IDs for cross-work uniqueness.
    passages: List[Passage] = []
    for p in raw.passages:
        passage_id = p.id if p.id.startswith(work_prefix) else f"{work_prefix}{p.id}"
        passages.append(
            Passage(
                id=passage_id,
                work=work,
                book=p.book,
                chapter=p.chapter,
                start_offset=p.start_offset,
                end_offset=p.end_offset,
                text=p.text,
                node_ids=p.node_ids,
                edge_ids=p.edge_ids,
            )
        )

    # Tag nodes with work.
    nodes = [Node(work=work, **n.model_dump(exclude={"work"})) for n in raw.nodes]

    return ChunkExtraction(nodes=nodes, edges=edges, passages=passages)


def merge_extractions(extractions: Iterable[ChunkExtraction]) -> Graph:
    """
    Merge multiple chunk-level extractions into a single Graph,
    performing simple de-duplication of nodes and edges by ID.
    """
    return merge_graph_with_extractions(None, list(extractions))


def merge_graph_with_extractions(
    existing: Graph | None,
    extractions: List[ChunkExtraction],
) -> Graph:
    """
    Merge new extractions into an existing graph (or build from scratch if existing is None).
    Uses the same dedup rules as merge_extractions: nodes by id, edges by (source, target, relationship).
    """
    if existing is None:
        node_by_id: dict[str, Node] = {}
        edge_by_key: dict[tuple[str, str, str], Edge] = {}
        passages: List[Passage] = []
    else:
        node_by_id = {n.id: n for n in existing.nodes}
        edge_by_key = {
            (e.source, e.target, e.relationship.strip()): e for e in existing.edges
        }
        passages = list(existing.passages)

    for ext in extractions:
        for node in ext.nodes:
            if node.id not in node_by_id:
                node_by_id[node.id] = node
        for edge in ext.edges:
            key = (edge.source, edge.target, edge.relationship.strip())
            if key not in edge_by_key:
                edge_by_key[key] = edge
        passages.extend(ext.passages)

    return Graph(
        schema_version=existing.schema_version if existing else "1.1.0",
        nodes=list(node_by_id.values()),
        edges=list(edge_by_key.values()),
        passages=passages,
    )


def infer_book_from_path(path: Path) -> int:
    """
    Infer the Republic book number from a chapter file path, assuming names like 'Book_01.md'.
    """

    stem = path.stem
    if stem.lower().startswith("book_"):
        try:
            return int(stem.split("_", 1)[1])
        except ValueError:
            pass
    raise ValueError(f"Unable to infer book number from path: {path}")

