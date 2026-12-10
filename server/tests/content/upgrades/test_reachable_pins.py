"""Whether an item version reaches release 2's terms through what it pins (AR-01), and that
an answer resting on a version the given stores lack is never cached: a later read with the
whole closure's stores must see it. What a declared default pins follows the data types it is
read with, so an answer is kept for those types only. Fictional items only; no database."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_model import TypeModel, core_types
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.project.item_kinds import ProjectItemKind, item_paths
from dmw.content.upgrades.process_ontology_1.currentness import (
    KnownAnswers,
    is_current,
    reaches_old_terms,
)
from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState, preflight_project
from dmw.content.versioning.ports import RepositoryPath, StoredFile
from dmw.kernel.ids import CollectionId, ItemId
from dmw.kernel.refs import CollectionVersionRef, GitObjectId
from tests.content.fictional_definitions import note_step
from tests.content.upgrades.release_2 import (
    PROCESS,
    SHAPES_ID,
    STEP_FILE,
    STEP_ID,
    file_bytes,
    workflow_file,
)
from tests.seed.seed_files import item_file_codec

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content.versioning.ports import VersionStore

OLD_STEP: Final = GitObjectId("1" * 40)
WORKFLOW: Final = GitObjectId("2" * 40)
CURRENT_STEP: Final = GitObjectId("3" * 40)
ARTIFACT: Final = GitObjectId("4" * 40)
ARTIFACT_ID: Final = "019a1111-0000-7000-8000-0000000000c1"
TYPES: Final = core_types()
CHOICE: Final = "https://example.invalid/fictional-types#Choice"
NOTE: Final = GitObjectId("5" * 40)
NOTE_ID: Final = "019a1111-0000-7000-8000-0000000000c2"
COMMIT: Final = GitObjectId("6" * 40)


class _Blobs:
    """A store that holds only some blobs, as one library's repository does."""

    def __init__(self, blobs: dict[GitObjectId, bytes]) -> None:
        self._blobs = blobs

    def read_blob(self, blob: GitObjectId) -> bytes | None:
        return self._blobs.get(blob)


def _store(blobs: dict[GitObjectId, bytes]) -> VersionStore:
    return cast("VersionStore", _Blobs(blobs))


class _OneStep(_Blobs):
    """A commit whose tree holds the step `NOTE` and nothing else."""

    def list_files(self, commit: GitObjectId, directory: RepositoryPath) -> list[StoredFile]:
        assert commit == COMMIT
        if directory != RepositoryPath("steps"):
            return []
        (path,) = item_paths(ProjectItemKind.STEP, ItemId.parse(NOTE_ID))
        return [StoredFile(path, NOTE)]


def _choosing(default: str) -> bytes:
    """A step file whose optional input takes an item version or a `Choice`, declared with
    `default`."""
    step = note_step("Note a choice", "item", default)
    (declared,) = step.definition.declared_inputs or ()
    either = declared.model_copy(update={"accepts": (*declared.accepts, TypeRef(type=CHOICE))})
    definition = step.definition.model_copy(update={"declared_inputs": (either,)})
    return item_file_codec().serialise(
        ItemId.parse(NOTE_ID), step.model_copy(update={"definition": definition})
    )


def _choice_as(base: BaseType) -> TypeModel:
    """The shipped types with `Choice` a kind of `base`."""
    return TypeModel(parents={**TYPES.parents, CHOICE: (base.value,)})


def test_a_pin_into_a_store_not_given_is_not_cached_as_current() -> None:
    library = _store({WORKFLOW: file_bytes(workflow_file(f"{STEP_ID}@{OLD_STEP}"))})
    dependency = _store({OLD_STEP: file_bytes(STEP_FILE)})
    known: dict[GitObjectId, bool] = {}
    codec = item_file_codec()

    # The library alone cannot read the step its Workflow pins: current for now, unknown.
    assert reaches_old_terms(WORKFLOW, (library,), codec, known, TYPES) is False
    assert WORKFLOW not in known

    # With the library it depends on, the old step is found through the pin.
    assert reaches_old_terms(WORKFLOW, (library, dependency), codec, known, TYPES) is True
    assert known == {WORKFLOW: True, OLD_STEP: True}


@pytest.mark.parametrize("named_in", [WORKFLOW, ARTIFACT], ids=["description", "artifact"])
def test_a_version_named_in_prose_or_an_artifact_is_no_dependency(named_in: GitObjectId) -> None:
    """PG-5: only structured fields pin; a run reads neither a description nor a value an
    artifact records, so naming an old version there holds nothing."""
    old_step = f"{STEP_ID}@{OLD_STEP}"
    described = {**workflow_file(f"{STEP_ID}@{CURRENT_STEP}"), "description": old_step}
    cited: dict[str, JsonValue] = {
        "content": {"citation": old_step},
        "derived_from": [],
        "description": "A fictional note that cites a step version.",
        "format": "dmw-artifact/1",
        "item_id": ARTIFACT_ID,
        "media_type": "application/json",
        "name": "Fictional citation",
        "schema": "fictional-citation/1",
    }
    store = _store(
        {
            OLD_STEP: file_bytes(STEP_FILE),
            CURRENT_STEP: file_bytes({**STEP_FILE, "instructions": "Name the parameter."}),
            WORKFLOW: file_bytes(described),
            ARTIFACT: file_bytes(cited),
        }
    )

    assert reaches_old_terms(named_in, (store,), item_file_codec(), {}, TYPES) is False


def test_what_a_default_pins_follows_the_types_each_version_reads_it_with() -> None:
    """Spec: C1-01 (Sol r1 S2); ADR-0032 D7: a default names a version only where its input
    does not take it as given. One unchanged step, read at a version whose model makes
    `Choice` text and then at one that makes it a number, pins nothing at the first and the
    old step at the second, so only the second reaches release 2's terms; an answer kept
    for the first is not the second's."""
    store = cast(
        "VersionStore",
        _OneStep({NOTE: _choosing(f"{STEP_ID}@{OLD_STEP}"), OLD_STEP: file_bytes(STEP_FILE)}),
    )
    codec = item_file_codec()
    known = KnownAnswers()

    assert is_current(store, COMMIT, codec, known, types=_choice_as(BaseType.STRING)) is True
    assert is_current(store, COMMIT, codec, known, types=_choice_as(BaseType.INTEGER)) is False


class _Tree(_Blobs):
    """A store with one commit whose tree holds the named files."""

    def __init__(self, blobs: dict[GitObjectId, bytes], files: list[StoredFile]) -> None:
        super().__init__(blobs)
        self._files = files

    def list_files(self, commit: GitObjectId, directory: RepositoryPath) -> list[StoredFile]:
        assert commit == COMMIT
        return [entry for entry in self._files if entry.path.segments[0] == directory.text]

    def blob_id_of(self, content: bytes) -> GitObjectId:
        header = f"blob {len(content)}\0".encode()
        return GitObjectId(hashlib.sha1(header + content, usedforsecurity=False).hexdigest())


def test_a_project_developing_the_process_ontology_keeps_its_domain_draft_untouched() -> None:
    """Spec: J-15 a: a project whose own `graph: model` module declares the DMW process
    ontology develops it as its domain data model, so the upgrade skips its domain-data-model
    items while still upgrading its `graph: process` items."""
    codec = item_file_codec()
    module_id = ItemId.parse("019a1111-0000-7000-8000-0000000000d1")
    example_id = ItemId.parse("019a1111-0000-7000-8000-0000000000d2")
    shapes_id = ItemId.parse(SHAPES_ID)
    draft_module = (
        f"# dmw-ontology-module/1\n# item_id: {module_id}\n# name: DMW process ontology draft\n\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        f"@prefix dmwp: <{PROCESS}> .\n"
        "<https://w3id.org/hisqu/dmw/process> a owl:Ontology .\n"
        "dmwp:Artifact a owl:Class .\n"
    ).encode()
    domain_example = file_bytes(
        {
            "format": "dmw-few-shot-example/1",
            "item_id": str(example_id),
            "name": "Fictional process example",
            "input_text": "One curated file.",
            "output_turtle": (
                f"@prefix dmwp: <{PROCESS}> .\n<https://example.invalid/x> a dmwp:Artifact .\n"
            ),
            "source": None,
            "notes": "",
            "tags": [],
        }
    )
    process_shapes = (
        f"# dmw-shapes/1\n# item_id: {shapes_id}\n# name: Fictional process shapes\n"
        "# inference: owl_2_rl\n# graph: process\n\n"
        f"@prefix dmwp: <{PROCESS}> .\n"
        "@prefix sh: <http://www.w3.org/ns/shacl#> .\n"
        "<https://example.invalid/s> a sh:NodeShape ; sh:targetClass dmwp:Artifact .\n"
    ).encode()
    mod_blob, ex_blob, sh_blob = (
        GitObjectId("a" * 40),
        GitObjectId("b" * 40),
        GitObjectId("c" * 40),
    )
    mod_file = StoredFile(item_paths(ProjectItemKind.ONTOLOGY_MODULE, module_id)[0], mod_blob)
    ex_file = StoredFile(item_paths(ProjectItemKind.FEW_SHOT_EXAMPLE, example_id)[0], ex_blob)
    sh_file = StoredFile(item_paths(ProjectItemKind.SHAPES, shapes_id)[0], sh_blob)
    collection = CollectionVersionRef(CollectionId.generate(), COMMIT)

    # Draft ontology + domain example alone: current, untouched.
    draft_only = cast(
        "VersionStore",
        _Tree({mod_blob: draft_module, ex_blob: domain_example}, [mod_file, ex_file]),
    )
    assert is_current(draft_only, COMMIT, codec, KnownAnswers(), types=TYPES) is True
    found = preflight_project(
        draft_only,
        collection,
        codec,
        libraries=(),
        closure_stores=(),
        closure_modules=lambda: (),
        types=TYPES,
    )
    assert found.state is UpgradeState.CURRENT
    assert found.edits == ()

    # Adding a stale `graph: process` shape: only the process shape is rewritten.
    with_process = cast(
        "VersionStore",
        _Tree(
            {mod_blob: draft_module, ex_blob: domain_example, sh_blob: process_shapes},
            [mod_file, ex_file, sh_file],
        ),
    )
    assert is_current(with_process, COMMIT, codec, KnownAnswers(), types=TYPES) is False
    upgradable = preflight_project(
        with_process,
        collection,
        codec,
        libraries=(),
        closure_stores=(),
        closure_modules=lambda: (),
        types=TYPES,
    )
    assert upgradable.state is UpgradeState.UPGRADABLE
    assert [edit.item_id for edit in upgradable.edits] == [shapes_id]


def test_an_older_pinned_step_naming_only_a_renamed_class_stays_current() -> None:
    """Spec: Q03/Q10 (`renamed_classes.py`): stored historical versions keep old renamed-class
    IRIs byte for byte and fit through the type model and process graph. A Workflow pinning an
    older step that names only a renamed class is not held, while a current top-level copy of
    that step still upgrades, and an older tool naming it in code still holds."""
    codec = item_file_codec()
    renamed_step = file_bytes(
        {
            "format": "dmw-step/2",
            "item_id": STEP_ID,
            "kind": "human",
            "name": "Review curated files",
            "description": "Checks a pre-rename change set.",
            "instructions": "Review the change set.",
            "inputs": {},
            "declared_inputs": [
                {
                    "name": "change",
                    "label": "Change",
                    "description": "Pre-rename input.",
                    "accepts": [
                        {
                            "type": f"{PROCESS}ChangeSet",
                            "holds": [f"{PROCESS}Artifact"],
                        }
                    ],
                    "required": True,
                    "default": None,
                }
            ],
            "response": {"kind": "text"},
        }
    )
    tool_id = ItemId.parse("019a1111-0000-7000-8000-0000000000e1")
    renamed_tool = (
        "// /// dmw-tool\n"
        '// format = "dmw-tool/1"\n'
        f'// item_id = "{tool_id}"\n'
        '// name = "pre_rename_tool"\n'
        '// description = "Reads an old class IRI in code."\n'
        '// runtime = "node"\n'
        '// model_use = "none"\n'
        "//\n"
        "// [outputs.result]\n"
        '// kind = "text"\n'
        "//\n"
        "// [limits]\n"
        "// timeout_seconds = 60\n"
        "// memory_megabytes = 128\n"
        "// output_megabytes = 16\n"
        "// ///\n"
        f'const CLASS = "{PROCESS}Artifact";\n'
    ).encode()
    tool_step_id = ItemId.parse("019a1111-0000-7000-8000-0000000000e2")
    tool_blob = GitObjectId("d" * 40)
    tool_step = file_bytes(
        {
            "format": "dmw-step/2",
            "item_id": str(tool_step_id),
            "kind": "tool",
            "name": "Run pre-rename tool",
            "description": "Pins a pre-rename tool.",
            "tool": f"{tool_id}@{tool_blob}",
            "input_slots": {},
            "inputs": {},
            "parameters": {},
            "propose": None,
            "limits": None,
            "requirements": [],
        }
    )
    step_blob = GitObjectId("e" * 40)
    tool_step_blob = GitObjectId("f" * 40)
    wf_id = ItemId.parse("019a1111-0000-7000-8000-0000000000e3")
    wf_step = file_bytes({**workflow_file(f"{STEP_ID}@{step_blob}"), "item_id": str(wf_id)})
    wf_tool = file_bytes(
        {**workflow_file(f"{tool_step_id}@{tool_step_blob}"), "item_id": str(wf_id)}
    )
    wf_blob = GitObjectId("7" * 40)
    wf_file = StoredFile(item_paths(ProjectItemKind.WORKFLOW, wf_id)[0], wf_blob)
    step_file = StoredFile(item_paths(ProjectItemKind.STEP, ItemId.parse(STEP_ID))[0], step_blob)
    collection = CollectionVersionRef(CollectionId.generate(), COMMIT)

    # 1. Workflow pinning an older step that names only a renamed class: current, not held.
    pinned_only = cast(
        "VersionStore", _Tree({wf_blob: wf_step, step_blob: renamed_step}, [wf_file])
    )
    assert reaches_old_terms(wf_blob, (pinned_only,), codec, {}, TYPES) is False
    assert is_current(pinned_only, COMMIT, codec, KnownAnswers(), types=TYPES) is True
    found = preflight_project(
        pinned_only,
        collection,
        codec,
        libraries=(),
        closure_stores=(),
        closure_modules=lambda: (),
        types=TYPES,
    )
    assert found.state is UpgradeState.CURRENT

    # 2. The exact same step as a current top-level item still upgrades.
    top_level = cast("VersionStore", _Tree({step_blob: renamed_step}, [step_file]))
    assert is_current(top_level, COMMIT, codec, KnownAnswers(), types=TYPES) is False
    upgradable = preflight_project(
        top_level,
        collection,
        codec,
        libraries=(),
        closure_stores=(),
        closure_modules=lambda: (),
        types=TYPES,
    )
    assert upgradable.state is UpgradeState.UPGRADABLE
    assert [edit.item_id for edit in upgradable.edits] == [ItemId.parse(STEP_ID)]

    # 3. Workflow pinning an older tool whose code names the renamed class still holds.
    pinned_tool = cast(
        "VersionStore",
        _Tree(
            {wf_blob: wf_tool, tool_step_blob: tool_step, tool_blob: renamed_tool},
            [wf_file],
        ),
    )
    assert reaches_old_terms(wf_blob, (pinned_tool,), codec, {}, TYPES) is True
    held = preflight_project(
        pinned_tool,
        collection,
        codec,
        libraries=(),
        closure_stores=(),
        closure_modules=lambda: (),
        types=TYPES,
    )
    assert held.state is UpgradeState.HELD
    assert [finding.location.item_id for finding in held.findings] == [wf_id]
