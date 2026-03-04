from __future__ import annotations

import unittest
from pathlib import Path

from .extractor import ChunkExtraction, ChunkExtractionRaw, chunk_text, merge_extractions
from .schema import Edge, Node, NodeType, Passage


class TestChunkText(unittest.TestCase):
    def test_chunk_text_respects_max_chars(self) -> None:
        text = (
            "para1 " * 10
            + "\n\n"
            + "para2 " * 10
            + "\n\n"
            + "para3 " * 10
        )
        chunks = chunk_text(book=1, chapter="Book_01", text=text, max_chunk_chars=100)

        # Should produce multiple chunks, none exceeding the requested max length.
        self.assertGreaterEqual(len(chunks), 2)
        for c in chunks:
            self.assertLessEqual(len(c.text), 100)


class TestMergeExtractions(unittest.TestCase):
    def test_merge_extractions_deduplicates_nodes_and_edges(self) -> None:
        n1 = Node(id="justice", label="Justice", type=NodeType.CONCEPT, description="d1")
        n2 = Node(id="socrates", label="Socrates", type=NodeType.PERSON, description="d2")

        e1 = Edge(
            source="socrates",
            target="justice",
            relationship="discusses",
            context="Socrates discusses justice.",
        )

        p1 = Passage(
            id="book_01_p001",
            book=1,
            chapter="Book_01",
            start_offset=0,
            end_offset=10,
            text="Socrates discusses justice.",
            node_ids=["socrates", "justice"],
            edge_ids=[],
        )

        ce1 = ChunkExtraction(nodes=[n1, n2], edges=[e1], passages=[p1])
        ce2 = ChunkExtraction(nodes=[n1], edges=[e1], passages=[])

        graph = merge_extractions([ce1, ce2])

        self.assertEqual({n.id for n in graph.nodes}, {"justice", "socrates"})
        self.assertEqual(len(graph.edges), 1)
        self.assertEqual(len(graph.passages), 1)


class TestChunkExtractionRawSanitize(unittest.TestCase):
    def test_sanitize_moves_node_like_object_out_of_edges(self) -> None:
        """
        Ensure that a node-shaped dict accidentally placed in the edges array
        is converted into a Node and not treated as an Edge.
        """

        base_node = Node(
            id="guardian",
            label="Guardian",
            type=NodeType.CONCEPT,
            description="A defender of the city.",
        )

        valid_edge = {
            "source": "guardian",
            "target": "war",
            "relationship": "requires_mastery_of",
            "context": "The guardian must master the art of war.",
        }

        node_like_in_edges = {
            "source": "natural_aptitude",
            "label": "Natural aptitude",
            "type": "Concept",
            "description": "Innate capability or fitness for a role.",
        }

        raw = ChunkExtractionRaw(
            nodes=[base_node],
            edges=[valid_edge, node_like_in_edges],
            passages=[],
        )

        # model_validator has already run; edges should contain only the valid edge dict,
        # and nodes should contain both the original and the converted extra node.
        self.assertEqual(len(raw.edges), 1)
        self.assertEqual(raw.edges[0]["target"], "war")

        node_ids = {n.id for n in raw.nodes}
        self.assertIn("guardian", node_ids)
        self.assertIn("natural_aptitude", node_ids)


if __name__ == "__main__":
    unittest.main()

