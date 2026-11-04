"""Reading the seed processes (`server/seed/processes`, WP8a) for the seed tests.

The seed is a tree of item files in their stored formats, one folder per item kind, plus
an invented corpus. Everything in it is fictional.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass, fields
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pygit2
import pyoxigraph
import pytest

from dmw.content.domain.project_items import ProcessItemVersion
from dmw.content.process.definition_files import DefinitionLimits
from dmw.content.process.tools import parse_tool
from dmw.content.project.item_files import ItemFileCodec
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import VersionRef
from dmw.threads.protocol.run_files import RunFile
from dmw.threads.tool_runs.request_document import REQUEST_FORMAT

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.domain.project_items import ProjectItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.threads.protocol.run_files import StagedFileSet

SEED_DIRECTORY: Final = Path(__file__).resolve().parents[2] / "seed" / "processes"
ITEMS_DIRECTORY: Final = SEED_DIRECTORY / "items"
"""The minimal acceptance slice: what the seed command loads."""
UPCOMING_DIRECTORY: Final = SEED_DIRECTORY / "upcoming"
"""Wave 2: items that need the Python tool runtime or the corpus-scope selector."""
CORPUS_DIRECTORY: Final = SEED_DIRECTORY / "corpus"
DIRECTORY_KINDS: Final = {
    "ontology-modules": ProjectItemKind.ONTOLOGY_MODULE,
    "shapes": ProjectItemKind.SHAPES,
    "competency-questions": ProjectItemKind.COMPETENCY_QUESTION,
    "few-shot-examples": ProjectItemKind.FEW_SHOT_EXAMPLE,
    "label-lists": ProjectItemKind.LABEL_LIST,
    "prompts": ProjectItemKind.PROMPT,
    "steps": ProjectItemKind.STEP,
    "workflows": ProjectItemKind.WORKFLOW,
    "tools": ProjectItemKind.TOOL,
    "skills": ProjectItemKind.SKILL,
    "artifacts": ProjectItemKind.ARTIFACT,
}
GUIDELINE_ITEM_ID: Final = "01a153ae-35c1-736a-b530-cd87165cf9ec"
"""The guideline artifact: seeded as a placeholder, replaced by what
`build_annotation_guideline` proposes. The annotate and extract steps read it."""
ONTOLOGY_MODULE_FILE: Final = "ontology-modules/petitions-core.ttl"
PETITIONS: Final = "http://example.invalid/petitions#"
SKOS: Final = "http://www.w3.org/2004/02/skos/core#"
RDFS: Final = "http://www.w3.org/2000/01/rdf-schema#"
TRIGGER_PHRASE: Final = f"{PETITIONS}triggerPhrase"
TERM_CARD_MODULE: Final = f"01a153ae-35c1-736a-b530-cd9f52b4c984@{'2' * 40}"
"""The module version the test's term cards name."""
TOOL_SDK: Final = Path(str(files("dmw.threads.tool_runs").joinpath("sdk")))
"""The tool SDK the server sends with every run (`tool_runs/2`), which the connector puts into
the run folder: seed tools run on it here, so their SDK calls are the real ones, never a copy
that drifts. The connector's sandbox is tested in the connector."""
PYTHON_LAUNCHER: Final = (
    Path(__file__).resolve().parents[3] / "connector/tool-launchers/python/dmw_tool_launcher.py"
)
"""The connector's own Python launcher, which starts a Python tool inside its run's limits."""


@dataclass(frozen=True, slots=True)
class SeedItem:
    path: Path
    kind: ProjectItemKind
    """The kind its folder names."""
    version: ProjectItemVersion


@cache
def content_defaults() -> dict[str, int]:
    """The shipped `[content]` settings, as the server applies them."""
    defaults_text = files("dmw.kernel").joinpath("configuration_defaults.toml").read_text()
    content: dict[str, int] = tomllib.loads(defaults_text)["content"]
    return content


def item_file_codec() -> ItemFileCodec:
    defaults = content_defaults()
    return ItemFileCodec(
        rdf=RdfItemCodec(
            syntax=OxigraphRdfSyntax(),
            limits=RdfItemLimits(
                maximum_item_bytes=defaults["maximum_item_bytes"],
                maximum_item_triples=defaults["maximum_item_triples"],
            ),
        ),
        definition_limits=DefinitionLimits(
            **{field.name: defaults[field.name] for field in fields(DefinitionLimits)}
        ),
    )


def declared_item_id(content: bytes) -> str:
    """The first `item_id` a file declares, in any of the item formats' headers."""
    text = content.decode()
    marker = "item_id"
    after = text[text.index(marker) + len(marker) :]
    return after.lstrip(" :=\"'").split()[0].strip("\"',")


@cache
def seed_items() -> tuple[SeedItem, ...]:
    """Every item of the slice, parsed by the server's codec at the version its bytes are."""
    codec = item_file_codec()
    items: list[SeedItem] = []
    for directory, kind in DIRECTORY_KINDS.items():
        for path in sorted((ITEMS_DIRECTORY / directory).glob("*")):
            content = path.read_bytes()
            reference = VersionRef.parse(f"{declared_item_id(content)}@{pygit2.hash(content)}")
            items.append(SeedItem(path, kind, codec.item_version(reference, content)))
    return tuple(items)


def items_of(kind: ProjectItemKind) -> list[SeedItem]:
    return [item for item in seed_items() if item.kind is kind]


def definitions() -> dict[VersionRef, ProcessContent]:
    return {
        item.version.reference: item.version.content
        for item in seed_items()
        if isinstance(item.version, ProcessItemVersion)
    }


def seed_file(relative: str) -> bytes:
    """A file of the slice, by its path under `items/`."""
    return (ITEMS_DIRECTORY / relative).read_bytes()


def run_seed_tool(
    tool_file: str,
    request: Mapping[str, object],
    folder: Path,
    items: Path = ITEMS_DIRECTORY,
    *,
    request_text: str | None = None,
    file_sets: Mapping[str, StagedFileSet] | None = None,
) -> dict[str, JsonValue]:
    """A seed tool's outputs: the checked-in tool of the seed's `items` (this slice's by
    default) run as the connector starts it (`_launch`), in `folder` as a run folder
    (dmw-tool-io/1): `request` gives its inputs' values and its parameters, and its derived
    data stays under `folder / "derived"`. A run the server sent gives its `request.json` as
    `request_text` and the file sets staged for it (`tests/api/connector_runs.py`), which the
    connector names in `run.json`. A Node tool is skipped where Node is not installed."""
    for part in ("out", "tmp", "derived", "models"):
        (folder / part).mkdir(parents=True, exist_ok=True)
    tool = (items / "tools" / tool_file).read_bytes()
    (folder / tool_file).write_bytes(tool)
    command, launch_environment = _launch(tool_file, tool, folder)
    if request_text is None:
        inputs = request.get("inputs", {})
        assert isinstance(inputs, dict)
        document = {
            "format": REQUEST_FORMAT,
            "tool": {"name": Path(tool_file).stem, "ref": tool_file},
            "parameters": request.get("parameters", {}),
            "inputs": {name: {"value": value} for name, value in inputs.items()},
            "model": None,
        }
        request_text = compact_json_text(document)
    (folder / "request.json").write_text(request_text, encoding="utf-8")
    run = RunFile(
        format="dmw-run/1",
        run_folder=str(folder),
        output_folder=str(folder / "out"),
        temporary_folder=str(folder / "tmp"),
        progress_file=str(folder / "tmp" / "progress.json"),
        derived_data_folder=str(folder / "derived"),
        model_folder=str(folder / "models"),
        workspace=None,
        workspace_files={},
        file_sets=dict(file_sets or {}),
    )
    (folder / "run.json").write_text(run.model_dump_json(), encoding="utf-8")
    errors = folder / "stderr.txt"
    with errors.open("w", encoding="utf-8") as stderr:
        # The connector keeps stdin open while the run lasts; closing it ends the run.
        process = subprocess.Popen(  # noqa: S603 - a checked-in seed tool, in a test folder
            command,
            cwd=folder,
            env={**os.environ, "DMW_RUN_FOLDER": str(folder), **launch_environment},
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=stderr,
        )
        assert process.stdin is not None
        try:
            returncode = process.wait(timeout=60)
        finally:
            process.stdin.close()
            if process.poll() is None:
                process.kill()
                process.wait()
    assert returncode == 0, errors.read_text(encoding="utf-8")[-1500:]
    result = json.loads((folder / "out" / "result.json").read_text(encoding="utf-8"))
    outputs: dict[str, JsonValue] = result["outputs"]
    return outputs


def _launch(tool_file: str, tool: bytes, folder: Path) -> tuple[list[str], dict[str, str]]:
    """How the connector starts a tool (processes.md P-6) and what it adds to the run's
    environment: Node with the server's SDK beside the tool; a `.py` tool through the
    connector's launcher, isolated, with the server's Python SDK beside it, the tool's memory
    limit and the run's write folders (connector/src/tools/python/pythonToolRuntime.ts). The
    test's own interpreter stands in for the tool's locked environment, which the connector's
    tests build."""
    if tool_file.endswith(".py"):
        shutil.copyfile(TOOL_SDK / "dmw_tool_sdk.py", folder / "dmw_tool_sdk.py")
        shutil.copyfile(PYTHON_LAUNCHER, folder / "dmw_tool_launcher.py")
        writes = [str(folder / "out"), str(folder / "derived")]
        launcher = str(folder / "dmw_tool_launcher.py")
        return [sys.executable, "-I", "-B", "-X", "utf8", launcher, tool_file], {
            "DMW_MEMORY_LIMIT_MEGABYTES": str(parse_tool(tool).content.limits.memory_megabytes),
            "DMW_READ_PATHS": "[]",
            "DMW_WRITE_PATHS": compact_json_text(writes),
        }
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is not installed")
    shutil.copyfile(TOOL_SDK / "dmw-tool-sdk.mjs", folder / "dmw-tool-sdk.mjs")
    return [node, tool_file], {}


def corpus_units() -> list[JsonValue]:
    """The fictional corpus as `text_units`, one unit per document."""
    lines = (CORPUS_DIRECTORY / "documents.jsonl").read_text(encoding="utf-8").splitlines()
    return [
        {
            "unit": record["key"],
            "text": record["text"],
            "text_sha256": "sha256:" + "0" * 64,
            "source_map": [],
        }
        for record in map(json.loads, lines)
    ]


@cache
def term_cards() -> tuple[dict[str, JsonValue], ...]:
    """Class cards of the ontology with three annotation properties, shaped like the
    `term_cards` value of `ontology_terms@2`."""
    store = pyoxigraph.Store()
    store.load(seed_file(ONTOLOGY_MODULE_FILE), format=pyoxigraph.RdfFormat.TURTLE)

    def literals(subject: pyoxigraph.NamedNode, predicate: str) -> list[JsonValue]:
        return [
            {"text": quad.object.value, "language": quad.object.language}
            for quad in store.quads_for_pattern(subject, pyoxigraph.NamedNode(predicate), None)
            if isinstance(quad.object, pyoxigraph.Literal)
        ]

    owl_class = pyoxigraph.NamedNode("http://www.w3.org/2002/07/owl#Class")
    rdf_type = pyoxigraph.NamedNode("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
    sub_class_of = pyoxigraph.NamedNode(f"{RDFS}subClassOf")
    cards: list[dict[str, JsonValue]] = []
    for quad in store.quads_for_pattern(None, rdf_type, owl_class):
        subject = quad.subject
        assert isinstance(subject, pyoxigraph.NamedNode)
        definitions_found = literals(subject, f"{SKOS}definition")
        cards.append(
            {
                "iri": subject.value,
                "kind": "class",
                "labels": literals(subject, f"{RDFS}label"),
                "definition": definitions_found[0] if definitions_found else None,
                "parents": [
                    parent.object.value
                    for parent in store.quads_for_pattern(subject, sub_class_of, None)
                    if isinstance(parent.object, pyoxigraph.NamedNode)
                ],
                "domain": [],
                "range": [],
                "module": TERM_CARD_MODULE,
                "annotations": {
                    property_iri: literals(subject, property_iri)
                    for property_iri in (TRIGGER_PHRASE, f"{SKOS}example", f"{SKOS}editorialNote")
                },
            }
        )
    return tuple(sorted(cards, key=lambda card: str(card["iri"])))
