"""Write a Turtle file as the regest view reads it: `dmw-regest-view <data.ttl> --ontology
<module.ttl>... [--profile <view.json>] [--language de] -o <view.json>`.

The served body of `GET …/knowledge-data/regest-view` (`dmw-regest-view/2`), made by D's one
projection (`project_regest_turtle`, as a worked example reads), from files instead of a
project. The shared regest view's own repository runs it to show its authors' data without a
server (M4 P7); no database, network or settings are read.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path
from typing import Final

from dmw.api.regest_view_body import MAXIMUM_REGEST_TRIPLES, RegestViewBody
from dmw.content.public.process import ABOX_VIEW_SCHEMA, AboxView
from dmw.content.public.project import (
    ModelGraph,
    ModuleGraph,
    OxigraphRdfSyntax,
    canonical_graph,
    model_graph,
)
from dmw.data import project_regest_turtle
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.refs import VersionRef

EXIT_CODE_USAGE: Final = 2


def _item(path: Path) -> str:
    """A file's item ID: the same UUID (version 7, as DMW's item IDs are) for the same file
    name, as an item keeps its ID across versions."""
    digest = bytearray(hashlib.sha256(f"dmw-regest-view:{path.name}".encode()).digest()[:16])
    digest[6] = 0x70 | (digest[6] & 0x0F)
    digest[8] = 0x80 | (digest[8] & 0x3F)
    return str(uuid.UUID(bytes=bytes(digest)))


def _blob_id(content: bytes) -> str:
    """The Git blob ID of a file's bytes: the version a file is known by in DMW."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


def _model(modules: list[Path]) -> tuple[str, ModelGraph]:
    syntax = OxigraphRdfSyntax()
    graphs: list[ModuleGraph] = []
    for path in modules:
        content = path.read_bytes()
        parsed = syntax.parse_turtle(content, maximum_triples=MAXIMUM_REGEST_TRIPLES * 10)
        graphs.append(
            ModuleGraph(
                reference=VersionRef.parse(f"{_item(path)}@{_blob_id(content)}"),
                name=path.stem,
                prefixes=parsed.prefixes,
                graph=canonical_graph(parsed.triples, syntax),
            )
        )
    # The data-model version a statement names: one ID for exactly these modules' bytes.
    joined = b"".join(sorted(module.reference.version.hexadecimal.encode() for module in graphs))
    return f"{_item(Path('data-model'))}@{_blob_id(joined)}", model_graph(graphs)


def regest_view_of_files(
    data: Path, modules: list[Path], profile: Path | None, language: str
) -> RegestViewBody:
    """`data` read with `modules` and the view `profile` (`dmw-abox-view/1`), as served."""
    abox = data.read_bytes()
    model, tbox = _model(modules)
    view: str | None = None
    notes: tuple[str, ...] = ()
    kinds: frozenset[str] = frozenset()
    if profile is not None:
        artifact = json.loads(profile.read_text(encoding="utf-8"))
        if artifact.get("schema") != ABOX_VIEW_SCHEMA:
            message = f"{profile} is no view profile ({ABOX_VIEW_SCHEMA})."
            raise ValueError(message)
        read = AboxView.model_validate(artifact["content"])
        notes = tuple(read.name_notes or ())
        kinds = frozenset(read.kind_properties or ())
        view = f"{_item(profile)}@{_blob_id(profile.read_bytes())}"
    regest = project_regest_turtle(
        VersionRef.parse(f"{_item(data)}@{_blob_id(abox)}"),
        model,
        abox,
        tbox,
        language,
        view=view,
        name_notes=notes,
        kind_properties=kinds,
        maximum_triples=MAXIMUM_REGEST_TRIPLES,
    )
    return RegestViewBody(
        document=regest.document,
        parts=regest.parts,
        results=regest.results,
        individuals=regest.individuals,
        terms=regest.terms,
    )


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dmw-regest-view", description=__doc__.split("\n\n")[0])
    parser.add_argument("data", type=Path, help="the Turtle file with the texts and statements")
    parser.add_argument("--ontology", type=Path, nargs="+", required=True, help="its modules")
    parser.add_argument("--profile", type=Path, help="the view profile (dmw-abox-view/1)")
    parser.add_argument("--language", default="de", help="the language names read in")
    parser.add_argument("-o", "--output", type=Path, required=True)
    try:
        parsed = parser.parse_args(arguments)
    except SystemExit as stop:
        return EXIT_CODE_USAGE if stop.code else 0
    body = regest_view_of_files(parsed.data, parsed.ontology, parsed.profile, parsed.language)
    parsed.output.parent.mkdir(parents=True, exist_ok=True)
    parsed.output.write_bytes(readable_json_bytes(body.model_dump(mode="json")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
