from __future__ import annotations

from pathlib import Path

from .main import run_etl


def test_etl_smoke() -> None:
    """
    Lightweight smoke test to ensure the ETL can run on at least one chapter
    and produce a non-empty Graph object with consistent references.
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

    assert graph.nodes, "ETL should produce at least one node"
    assert graph.edges, "ETL should produce at least one edge"
    graph.validate_references()

