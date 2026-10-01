"""Build a whole-document index from exact SourceDocument JSONL and a local model."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from embedding.local_encoder import LocalSentenceTransformer
from embedding.index_builder import validate_build_configuration
from pydantic import ValidationError

from datamodel_workflow.generation.example_index import build_example_index
from datamodel_workflow.generation.stages.modelling import SourceDocument


def read_sources(path: Path) -> tuple[SourceDocument, ...]:
    sources = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                sources.append(SourceDocument.model_validate_json(line))
            except ValidationError:
                raise ValueError(
                    f"source line {line_number} violates the exact-source contract"
                ) from None
    return tuple(sources)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sources", required=True, type=Path, help="Exact SourceDocument JSONL"
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--model-path", required=True, type=Path, help="Existing local model directory"
    )
    parser.add_argument("--model-id", required=True)
    parser.add_argument(
        "--model-version",
        required=True,
        help="Exact checkpoint revision or content identity",
    )
    parser.add_argument("--dimension", required=True, type=int)
    parser.add_argument("--preprocessing-version", default="exact-whole-document-v1")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--batch-size", default=32, type=int)
    args = parser.parse_args(argv)
    validate_build_configuration(
        model_id=args.model_id,
        model_version=args.model_version,
        preprocessing_version=args.preprocessing_version,
        dimension=args.dimension,
        batch_size=args.batch_size,
    )
    sources = read_sources(args.sources)
    encoder = LocalSentenceTransformer(
        args.model_path, device=args.device, batch_size=args.batch_size
    )
    revision = build_example_index(
        args.output,
        sources,
        embedder=encoder,
        model_id=args.model_id,
        model_version=args.model_version,
        dimension=args.dimension,
        preprocessing_version=args.preprocessing_version,
        batch_size=args.batch_size,
    )
    print(
        json.dumps(
            {
                "index_path": str(args.output.resolve()),
                "index_revision": revision,
                "document_count": len(sources),
                "granularity": "whole-document",
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
