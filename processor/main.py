from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import List, Optional

from .extractor import (
    ChunkExtraction,
    TextChunk,
    chunk_text,
    extract_chunk,
    infer_book_from_path,
    merge_extractions,
    merge_graph_with_extractions,
)
from .schema import Graph
from .storage import init_db, upsert_graph


logger = logging.getLogger("dialectica.etl")


def _project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def process_chapter(
    path: Path,
    model: Optional[str] = None,
    work: str = "plato/republic",
) -> List[ChunkExtraction]:
    """
    Run extraction over a single markdown chapter file.
    """

    raw = path.read_text(encoding="utf-8")
    book = infer_book_from_path(path)
    chapter = path.stem

    chunks: List[TextChunk] = chunk_text(book=book, chapter=chapter, text=raw)
    logger.info("Processing %s (%d chunks)", path.name, len(chunks))

    extractions: List[ChunkExtraction] = []
    for idx, chunk in enumerate(chunks, start=1):
        logger.info("  Extracting chunk %d/%d for %s", idx, len(chunks), path.name)
        ext = extract_chunk(chunk, model=model, work=work)
        extractions.append(ext)

    return extractions


def run_etl(
    data_dir: Path,
    output_json: Path,
    sqlite_db: Optional[Path] = None,
    model: Optional[str] = None,
    incremental: bool = False,
    books: Optional[List[int]] = None,
    work: str = "plato/republic",
) -> Graph:
    """
    Execute the full ETL: read markdown, call the LLM extractor, merge, and persist.
    When incremental is True, load existing graph from output_json (if present),
    process only the requested books (or all chapters in data_dir), merge new extractions
    into the existing graph, then save. To add a new work (e.g. Symposium), run with
    --incremental --data-dir data/works/plato/symposium --work plato/symposium; only
    that directory is processed and merged into the existing graph.
    """

    chapter_paths = sorted(data_dir.glob("Book_*.md"))
    if not chapter_paths:
        raise FileNotFoundError(f"No chapter files found in {data_dir}")

    if books is not None:
        book_set = set(books)
        chapter_paths = [p for p in chapter_paths if infer_book_from_path(p) in book_set]
        if not chapter_paths:
            raise FileNotFoundError(
                f"No chapter files found in {data_dir} for books {sorted(book_set)}"
            )
        logger.info("Restricting to books %s: %d chapter(s)", sorted(book_set), len(chapter_paths))

    existing: Optional[Graph] = None
    if incremental and output_json.exists():
        existing = Graph.model_validate_json(output_json.read_text(encoding="utf-8"))
        logger.info("Loaded existing graph from %s (%d nodes, %d edges)", output_json, len(existing.nodes), len(existing.edges))

    all_extractions: List[ChunkExtraction] = []
    for chapter_path in chapter_paths:
        all_extractions.extend(process_chapter(chapter_path, model=model, work=work))

    graph = merge_graph_with_extractions(existing, all_extractions)

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(
        graph.model_dump_json(indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    logger.info("Wrote graph JSON to %s", output_json)

    if sqlite_db is not None:
        init_db(sqlite_db)
        upsert_graph(graph, sqlite_db)
        logger.info("Upserted graph into SQLite at %s", sqlite_db)

    return graph


def main(argv: Optional[list[str]] = None) -> None:
    root = _project_root()
    default_data_dir = root / "data" / "works" / "plato" / "republic"
    default_output_json = root / "visualizer" / "public" / "graph_data.json"
    default_sqlite = root / "processor" / "dialectica.db"

    parser = argparse.ArgumentParser(
        description="Dialectica ETL: extract a knowledge graph from Plato's Republic."
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=default_data_dir,
        help="Path to the work directory (e.g. data/works/plato/republic).",
    )
    parser.add_argument(
        "--work",
        type=str,
        default="plato/republic",
        help="Namespace for this run (e.g. plato/republic). Used to tag passages and nodes.",
    )
    parser.add_argument(
        "--output-json",
        type=Path,
        default=default_output_json,
        help=f"Path to write consolidated graph_data.json (default: {default_output_json})",
    )
    parser.add_argument(
        "--sqlite-db",
        type=Path,
        default=default_sqlite,
        help=f"Optional SQLite database file for indexing (default: {default_sqlite})",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="LLM model name to use for extraction (overrides DIALECTICA_MODEL env var).",
    )
    parser.add_argument(
        "--no-sqlite",
        action="store_true",
        help="Disable SQLite persistence and only write graph_data.json.",
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Load existing graph from output-json, merge new extractions into it, then save.",
    )
    parser.add_argument(
        "--books",
        type=int,
        nargs="*",
        default=None,
        metavar="N",
        help="Process only these book numbers (e.g. --books 1 2 3). Default: all books in data-dir.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose logging.",
    )

    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    sqlite_db: Optional[Path] = None if args.no_sqlite else args.sqlite_db

    run_etl(
        data_dir=args.data_dir,
        output_json=args.output_json,
        sqlite_db=sqlite_db,
        model=args.model,
        incremental=args.incremental,
        books=args.books,
        work=args.work,
    )


if __name__ == "__main__":
    main()

