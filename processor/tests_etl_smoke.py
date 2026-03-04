from __future__ import annotations

import os
import unittest
from pathlib import Path

from .main import run_etl


class TestETLSmoke(unittest.TestCase):
    @unittest.skipUnless(
        os.getenv("DIALECTICA_LIVE_ETL") == "1",
        "Live ETL smoke test is skipped by default to avoid LLM usage.",
    )
    def test_etl_smoke(self) -> None:
        """
        Optional live smoke test to ensure the ETL can run on at least one chapter
        and produce a non-empty Graph object with consistent references.

        NOTE: This test calls the LLM. To enable it, set the environment variable
        DIALECTICA_LIVE_ETL=1 before running the test suite.
        """

        root = Path(__file__).resolve().parents[1]
        data_dir = root / "data" / "republic_chapters"
        output_json = root / "visualizer" / "public" / "graph_data_test.json"

        graph = run_etl(
            data_dir=data_dir,
            output_json=output_json,
            sqlite_db=None,
            model="gpt-4.1-mini",
        )

        self.assertTrue(graph.nodes, "ETL should produce at least one node")
        self.assertTrue(graph.edges, "ETL should produce at least one edge")
        graph.validate_references()


if __name__ == "__main__":
    unittest.main()
