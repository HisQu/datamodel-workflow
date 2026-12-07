"""One Workflow version as a draft Workflow RO-Crate 1.1 (process-governance.md GW-11). Pure.

The crate holds the Workflow's own item file as its main entity, every item file of its
pinned closure as DMW stores it, and the derived process graph as Turtle, each with its
SHA-256. `ro-crate-metadata.json` describes them in RO-Crate 1.3 terms:

- the main entity is `File`, `SoftwareSourceCode`, `ComputationalWorkflow` and `HowTo`, as
  Workflow RO-Crate 1.1 requires of a workflow that lists its steps; each placement is a
  `HowToStep` whose `workExample` is the step or Workflow file it runs (the spec's
  `HowTo`/`HowToStep` typing, with `ComputationalWorkflow` added);
- its `programmingLanguage` is DMW's process language, named by the DMW process ontology;
- its inputs and outputs are Bioschemas `FormalParameter`s, typed by the classes they take.

A draft: `creativeWorkStatus` says so, and no licence is chosen for it, so the crate's
licence says that in words. No DOI, no deposit, no Run crate.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.content.process.definition_files import DEFINITION_FORMATS
from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.process.workflows import placed_version
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.digests import sha256_hex
from dmw.kernel.json_forms import readable_json_bytes

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime

    from pydantic import JsonValue

    from dmw.content.process.datatypes.type_refs import TypeRef
    from dmw.content.process.declarations.model import InputDeclaration, OutputDeclaration
    from dmw.content.process.declarations.workflow_declarations import WorkflowDeclarations
    from dmw.content.process.workflows import WorkflowContent, WorkflowStep
    from dmw.kernel.refs import CollectionVersionRef, VersionRef

METADATA_FILE: Final = "ro-crate-metadata.json"
PROCESS_GRAPH_FILE: Final = "process-graph.ttl"
DRAFT_LICENCE: Final = "No licence chosen yet (draft)"
"""Licences are the owner's to choose; a draft names none."""

RO_CRATE: Final = "https://w3id.org/ro/crate/1.3"
WORKFLOW_RO_CRATE: Final = "https://w3id.org/workflowhub/workflow-ro-crate/1.1"
_COMPUTATIONAL_WORKFLOW: Final = "https://bioschemas.org/profiles/ComputationalWorkflow/1.0-RELEASE"
_FORMAL_PARAMETER: Final = "https://bioschemas.org/profiles/FormalParameter/1.0-RELEASE"
_LANGUAGE_ID: Final = "#dmw-process-language"
_ENCODINGS: Final = {
    ".json": "application/json",
    ".md": "text/markdown",
    ".ttl": "text/turtle",
    ".py": "text/x-python",
    ".mjs": "text/javascript",
}


@dataclass(frozen=True, slots=True)
class CrateFile:
    """An item version's stored file, at its path in the crate."""

    path: str
    reference: VersionRef
    kind: str
    """Its item kind, such as `step`."""
    content: bytes


@dataclass(frozen=True, slots=True)
class CrateWorkflow:
    """The Workflow version a crate is of, as its content version resolves it."""

    file: CrateFile
    content: WorkflowContent
    declarations: WorkflowDeclarations
    content_version: CollectionVersionRef
    committed_at: datetime
    """When the content version was made: the crate's date, so the same version gives the
    same crate."""


def crate_path(directory: str, reference: VersionRef, suffix: str) -> str:
    """Where an item version's file goes: by kind, item and version, so two versions of
    one item never share a path."""
    return f"{directory}/{reference.item_id}@{reference.version}{suffix}"


def workflow_crate(
    workflow: CrateWorkflow, closure: Sequence[CrateFile], process_graph: bytes
) -> bytes:
    """The crate as a zip: the metadata file, the Workflow's file, its closure's files and
    the process graph. A closure file at the Workflow's own path is the Workflow's."""
    files = {item.path: item for item in (workflow.file, *closure)}
    metadata = crate_metadata(workflow, tuple(files.values()), process_graph)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(_entry(METADATA_FILE), readable_json_bytes(metadata))
        for path in sorted(files):
            archive.writestr(_entry(path), files[path].content)
        archive.writestr(_entry(PROCESS_GRAPH_FILE), process_graph)
    return buffer.getvalue()


def crate_metadata(
    workflow: CrateWorkflow, files: Sequence[CrateFile], process_graph: bytes
) -> dict[str, JsonValue]:
    """The RO-Crate metadata document."""
    content = workflow.content
    main = workflow.file
    inputs = [_input(item) for item in workflow.declarations.inputs]
    outputs = [_output(item) for item in workflow.declarations.outputs]
    by_reference = {str(item.reference): item.path for item in files}
    steps = [_step(index, use, by_reference) for index, use in enumerate(content.steps, 1)]
    others = [item for item in files if item.path != main.path]
    paths = [item.path for item in others]
    graph: list[JsonValue] = [
        {
            "@id": METADATA_FILE,
            "@type": "CreativeWork",
            "conformsTo": [{"@id": RO_CRATE}, {"@id": WORKFLOW_RO_CRATE}],
            "about": {"@id": "./"},
        },
        {
            "@id": "./",
            "@type": "Dataset",
            "name": f"{content.name} (draft)",
            "description": (
                f"A draft Workflow RO-Crate of the DMW Workflow version {main.reference}, its "
                f"pinned closure as resolved at content version {workflow.content_version}, and "
                "the process graph of the project's whole process content at that version, not "
                "only of this Workflow."
            ),
            "datePublished": workflow.committed_at.isoformat(),
            "license": DRAFT_LICENCE,
            "creativeWorkStatus": "Draft",
            "version": str(main.reference.version),
            "conformsTo": [{"@id": WORKFLOW_RO_CRATE}],
            "mainEntity": {"@id": main.path},
            "hasPart": [{"@id": path} for path in (main.path, *paths, PROCESS_GRAPH_FILE)],
        },
        {
            **_file(main),
            "@type": ["File", "SoftwareSourceCode", "ComputationalWorkflow", "HowTo"],
            "name": content.name,
            "description": content.description,
            "conformsTo": {"@id": _COMPUTATIONAL_WORKFLOW},
            "programmingLanguage": {"@id": _LANGUAGE_ID},
            "input": [{"@id": item["@id"]} for item in inputs],
            "output": [{"@id": item["@id"]} for item in outputs],
            "step": [{"@id": item["@id"]} for item in steps],
        },
        {
            "@id": _LANGUAGE_ID,
            "@type": "ComputerLanguage",
            "name": "DMW process language",
            "identifier": {"@id": PROCESS_NAMESPACE},
            "url": {"@id": PROCESS_NAMESPACE},
            "version": DEFINITION_FORMATS[ProjectItemKind.WORKFLOW],
        },
        {
            "@id": WORKFLOW_RO_CRATE,
            "@type": ["CreativeWork", "Profile"],
            "name": "Workflow RO-Crate",
            "version": "1.1",
        },
        *inputs,
        *outputs,
        *steps,
        *(_file(item) for item in others),
        {
            "@id": PROCESS_GRAPH_FILE,
            "@type": "File",
            "name": "Process graph",
            "description": (
                "The derived process graph (PG-2) of the project's whole process content at "
                f"content version {workflow.content_version}, as canonical N-Triples, which is "
                "also Turtle; it covers more than this Workflow."
            ),
            "encodingFormat": "text/turtle",
            "contentSize": str(len(process_graph)),
            "sha256": sha256_hex(process_graph),
        },
    ]
    return {"@context": f"{RO_CRATE}/context", "@graph": graph}


def _file(item: CrateFile) -> dict[str, JsonValue]:
    suffix = "." + item.path.rpartition(".")[2]
    return {
        "@id": item.path,
        "@type": "File",
        "name": f"{item.kind} {item.reference.item_id}",
        "identifier": str(item.reference),
        "encodingFormat": _ENCODINGS.get(suffix, "text/plain"),
        "contentSize": str(len(item.content)),
        "sha256": sha256_hex(item.content),
    }


def _input(declaration: InputDeclaration) -> dict[str, JsonValue]:
    return {
        **_parameter("input", declaration.name, declaration.accepts),
        "valueRequired": declaration.required,
        "description": declaration.description,
    }


def _output(declaration: OutputDeclaration) -> dict[str, JsonValue]:
    return _parameter("output", declaration.name, declaration.produces)


def _parameter(direction: str, name: str, types: Sequence[TypeRef]) -> dict[str, JsonValue]:
    """A Workflow input or output as a FormalParameter, typed by the classes it takes."""
    return {
        "@id": f"#{direction}-{name}",
        "@type": "FormalParameter",
        "conformsTo": {"@id": _FORMAL_PARAMETER},
        "name": name,
        "additionalType": [{"@id": item.type} for item in types],
        "multipleValues": any(item.many for item in types),
    }


def _step(position: int, use: WorkflowStep, by_reference: dict[str, str]) -> dict[str, JsonValue]:
    """A placement as a HowToStep; its `workExample` is the file it runs, where the crate
    holds it. An abstract step runs what the Workflow nesting it binds, so it has none."""
    step: dict[str, JsonValue] = {
        "@id": f"#step-{use.key}",
        "@type": "HowToStep",
        "name": use.key,
        "position": position,
    }
    placed = placed_version(use)
    if placed is not None and placed in by_reference:
        step["workExample"] = {"@id": by_reference[placed]}
    return step


def _entry(path: str) -> zipfile.ZipInfo:
    """A zip entry with a fixed time, so the same crate gives the same bytes."""
    entry = zipfile.ZipInfo(path, date_time=(1980, 1, 1, 0, 0, 0))
    entry.compress_type = zipfile.ZIP_DEFLATED
    return entry
