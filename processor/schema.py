from __future__ import annotations

from enum import Enum
from typing import List, Dict, Optional

from pydantic import BaseModel, Field


class NodeType(str, Enum):
    CONCEPT = "Concept"
    PERSON = "Person"
    LOCATION = "Location"


class Node(BaseModel):
    """
    Fundamental entity in the Republic knowledge graph.
    """

    id: str = Field(
        ...,
        description="Stable unique identifier, snake_case (e.g. 'justice', 'socrates').",
    )
    label: str = Field(
        ...,
        description="Human-readable name as it appears in the text.",
    )
    type: NodeType = Field(
        ...,
        description="High-level category of this node (Concept, Person, Location).",
    )
    description: str = Field(
        ...,
        description="One-sentence summary of this node in the context of the Republic.",
    )
    work: Optional[str] = Field(
        default=None,
        description="Optional namespace for this node (e.g. 'plato/republic').",
    )


class Edge(BaseModel):
    """
    Relationship between two nodes.
    """

    id: Optional[str] = Field(
        default=None,
        description="Optional stable identifier for the edge; if omitted, can be derived from (source, target, relationship).",
    )
    source: str = Field(
        ...,
        description="ID of the source node.",
    )
    target: str = Field(
        ...,
        description="ID of the target node.",
    )
    relationship: str = Field(
        ...,
        description="Short verb phrase describing the relation (e.g. 'argues against', 'defines', 'is analogous to').",
    )
    context: str = Field(
        ...,
        description="Brief quote or explanation from the Republic justifying this connection.",
    )


class Passage(BaseModel):
    """
    Concrete textual support in the Republic.
    """

    id: str = Field(
        ...,
        description="Stable identifier for this passage (e.g. 'book_01_p001').",
    )
    work: str = Field(
        default="plato/republic",
        description="Namespace for this passage (e.g. 'plato/republic').",
    )
    book: int = Field(
        ...,
        description="Book number within the Republic (1-10).",
    )
    chapter: Optional[str] = Field(
        default=None,
        description="Optional finer-grained chapter/section identifier, if available.",
    )
    start_offset: int = Field(
        ...,
        description="Character offset from the start of the source markdown where this passage begins.",
    )
    end_offset: int = Field(
        ...,
        description="Character offset from the start of the source markdown where this passage ends.",
    )
    text: str = Field(
        ...,
        description="The raw passage text.",
    )
    node_ids: List[str] = Field(
        default_factory=list,
        description="IDs of nodes that this passage is especially relevant to.",
    )
    edge_ids: List[str] = Field(
        default_factory=list,
        description="IDs of edges that this passage is especially relevant to.",
    )


class Graph(BaseModel):
    """
    Top-level container for the Republic knowledge graph.
    """

    schema_version: str = Field(
        "1.1.0",
        description="Version of the graph schema to keep ETL and consumers in sync.",
    )
    nodes: List[Node] = Field(
        default_factory=list,
        description="All nodes in the graph.",
    )
    edges: List[Edge] = Field(
        default_factory=list,
        description="All edges in the graph.",
    )
    passages: List[Passage] = Field(
        default_factory=list,
        description="Textual passages used as evidence for nodes and edges.",
    )

    def node_index(self) -> Dict[str, Node]:
        return {node.id: node for node in self.nodes}

    def validate_references(self) -> None:
        """
        Ensure that all edges and passage references point to existing nodes/edges.
        Raises ValueError on inconsistency.
        """

        node_ids = {n.id for n in self.nodes}
        edge_ids = {e.id for e in self.edges if e.id is not None}

        for e in self.edges:
            if e.source not in node_ids:
                raise ValueError(f"Edge {e!r} has unknown source node '{e.source}'")
            if e.target not in node_ids:
                raise ValueError(f"Edge {e!r} has unknown target node '{e.target}'")

        for p in self.passages:
            for nid in p.node_ids:
                if nid not in node_ids:
                    raise ValueError(
                        f"Passage {p.id!r} references unknown node id '{nid}'"
                    )
            for eid in p.edge_ids:
                if eid not in edge_ids:
                    raise ValueError(
                        f"Passage {p.id!r} references unknown edge id '{eid}'"
                    )


