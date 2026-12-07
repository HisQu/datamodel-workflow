"""A Workflow version packaged as a draft Workflow RO-Crate 1.1 (process-governance.md GW-11):
the crate passes the profile's REQUIRED checks (roc-validator, a dev dependency), its main
entity is the Workflow with its steps and typed parameters, and every file it lists has
the digest it states. Fictional definitions only."""

from __future__ import annotations

import hashlib
import io
import json
import warnings
import zipfile
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from rocrate_validator import models, services

from dmw.content.ontology_releases.workflow_crate import (
    DRAFT_LICENCE,
    METADATA_FILE,
    PROCESS_GRAPH_FILE,
    CrateFile,
    CrateWorkflow,
    workflow_crate,
)
from dmw.content.process.declarations.model import OutputDeclaration, WorkflowInputDeclaration
from dmw.content.process.declarations.workflow_declarations import WorkflowDeclarations
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from tests.content.fictional_definitions import workflow
from tests.support import at, each

if TYPE_CHECKING:
    from pathlib import Path

_TEXT = "http://www.w3.org/2001/XMLSchema#string"

type Entities = dict[str, object]
"""A crate's metadata entities by `@id`, as decoded JSON."""


def linked(entities: Entities, entity: object, *path: str | int) -> object:
    """The entity that `entity`'s reference at `path` names."""
    return entities[str(at(entity, *path, "@id"))]


def assert_valid_workflow_crate(crate: bytes, folder: Path) -> Entities:
    """The crate unpacked into `folder` passes Workflow RO-Crate 1.1 at REQUIRED; its
    metadata document, by `@id`."""
    with zipfile.ZipFile(io.BytesIO(crate)) as archive:
        archive.extractall(folder)
    with warnings.catch_warnings():
        # The validator's own rdflib use, not the crate's.
        warnings.filterwarnings("ignore", "ConjunctiveGraph is deprecated", DeprecationWarning)
        result = services.validate(
            services.ValidationSettings(
                rocrate_uri=str(folder),
                profile_identifier="workflow-ro-crate-1.1",
                requirement_severity=models.Severity.REQUIRED,
            )
        )
    assert not result.has_issues(), [issue.message for issue in result.get_issues()]
    metadata = json.loads((folder / METADATA_FILE).read_text(encoding="utf-8"))
    return {str(at(entity, "@id")): entity for entity in each(metadata, "@graph")}


def _reference(item: str, blob: str) -> VersionRef:
    return VersionRef.parse(f"{item}@{blob * 40}")


def _crate() -> bytes:
    annotate, review, propose = (
        _reference("01900000-0000-7000-8000-000000000001", "a"),
        _reference("01900000-0000-7000-8000-000000000002", "b"),
        _reference("01900000-0000-7000-8000-000000000003", "c"),
    )
    reference = _reference("01900000-0000-7000-8000-000000000004", "d")
    content = workflow(str(annotate), str(review), str(propose))
    declarations = WorkflowDeclarations(
        inputs=(
            WorkflowInputDeclaration.model_validate(
                {
                    "name": "document",
                    "accepts": [{"type": _TEXT}],
                    "required": True,
                    "label": "Document",
                    "description": "The fictional document to annotate.",
                    "destination": "annotate.document",
                }
            ),
        ),
        outputs=(
            OutputDeclaration.model_validate({"name": "proposal", "produces": [{"type": _TEXT}]}),
        ),
        inputs_derived=False,
        resolved=True,
    )
    steps = [
        CrateFile(f"steps/{ref.item_id}@{ref.version}.json", ref, "step", b'{"kind": "step"}\n')
        for ref in (annotate, review, propose)
    ]
    main = CrateFile(
        f"workflows/{reference.item_id}@{reference.version}.json",
        reference,
        "workflow",
        content.model_dump_json().encode(),
    )
    crate = CrateWorkflow(
        file=main,
        content=content,
        declarations=declarations,
        content_version=CollectionVersionRef.parse(
            f"01900000-0000-7000-8000-0000000000c0@{'e' * 40}"
        ),
        committed_at=datetime(2026, 12, 7, 1, 0, tzinfo=UTC),
    )
    return workflow_crate(crate, steps, b"<urn:x> <urn:y> <urn:z> .\n")


def test_a_workflow_version_is_a_valid_draft_workflow_ro_crate(tmp_path: Path) -> None:
    entities = assert_valid_workflow_crate(_crate(), tmp_path)

    root = entities["./"]
    main = linked(entities, root, "mainEntity")
    assert set(each(main, "@type")) == {
        "File",
        "SoftwareSourceCode",
        "ComputationalWorkflow",
        "HowTo",
    }
    assert (at(root, "creativeWorkStatus"), at(root, "license")) == ("Draft", DRAFT_LICENCE)
    steps = [linked(entities, main, "step", index) for index in range(len(each(main, "step")))]
    assert [(at(step, "name"), at(step, "position")) for step in steps] == [
        ("annotate", 1),
        ("review", 2),
        ("propose", 3),
    ]
    assert all(at(linked(entities, step, "workExample"), "@type") == "File" for step in steps)
    document = linked(entities, main, "input", 0)
    assert len(each(main, "input")) == 1
    assert (at(document, "@type"), at(document, "valueRequired")) == ("FormalParameter", True)
    assert at(document, "additionalType") == [{"@id": _TEXT}]
    assert at(linked(entities, main, "programmingLanguage"), "@type") == "ComputerLanguage"


def test_every_listed_file_has_the_digest_it_states(tmp_path: Path) -> None:
    entities = assert_valid_workflow_crate(_crate(), tmp_path)

    listed = [str(at(part, "@id")) for part in each(entities["./"], "hasPart")]
    assert PROCESS_GRAPH_FILE in listed
    for path in listed:
        digest = hashlib.sha256((tmp_path / path).read_bytes()).hexdigest()
        assert at(entities[path], "sha256") == digest


def test_a_draft_claims_no_bioschemas_conformance(tmp_path: Path) -> None:
    """A draft lacks what Bioschemas ComputationalWorkflow asks of a conforming workflow
    (creator, dates, licence, URL), so it says it conforms only to Workflow RO-Crate."""
    entities = assert_valid_workflow_crate(_crate(), tmp_path)

    main = linked(entities, entities["./"], "mainEntity")
    assert isinstance(main, dict)
    assert "conformsTo" not in main


def test_the_same_version_gives_the_same_crate() -> None:
    assert _crate() == _crate()
