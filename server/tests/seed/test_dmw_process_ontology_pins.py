"""Spec (the orchestrator's brief, package ontology-self-pin; Johannes, 9 Dec 01:22: "it woudl be
the easiest validation for it to do it through itself"): the project "DMW process ontology"
develops DMW's own ontology through the loop DMW has for other teams' ontologies. Its drafts are
pinned to the files DMW ships, followed on branch v2:

- an installation seeded before the pins gets them by loading the seed again, each pin naming
  the draft as the project holds it, so the first import brings the draft to the branch;
- a commit to the followed file becomes a proposed change set in the project (the background
  check);
- a change reviewed and merged in the project becomes an upstream proposal: the file at the
  imported commit with exactly that change and every other byte kept, cut from that commit.
  Opening the draft pull request is module A's GitHub App's and is not run here.

A local Git repository stands for DMW's own; the seed is copied with its address. The shipped
library as its session install left it (`shipped_library_world`). MongoDB; fictional people.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import shutil
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.api.resources import APPLICATION_RESOURCES_STATE_KEY, ApplicationResources
from dmw.api.upstream_follows import follow_upstream_modules
from dmw.content.public.process import ArtifactContent, ProjectBindings
from dmw.content.public.project import read_item_file
from dmw.content.public.reviews import UpstreamModules
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.json_forms import readable_json_bytes
from dmw.kernel.released_ontologies import released_ontology
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.loader_change_sets import merge_loader_change_set
from tests.api.library_extraction import LIBRARY
from tests.api.shipped_library import (
    SHIPPED_LIBRARY_GROUP,
    ShippedLibraryWorld,
    shipped_load_outcome,
)
from tests.api.test_dmw_library import _installing, _log_in_headers
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD
from tests.seeding.in_process import TestClientTransport
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.content.public.project import ChangeSetView, PreparedUpstreamChange
    from dmw.kernel.config import DmwSettings
    from dmw.seeding.api_client import ChangeSetHead, SignedInUser

pytestmark = [pytest.mark.mongo_integration, pytest.mark.xdist_group(SHIPPED_LIBRARY_GROUP)]

SEED: Final = Path(__file__).resolve().parents[2] / "seed" / "dmw-process-ontology"
PINS_FILE: Final = Path("items") / "artifacts" / "dmw-process-ontology-upstream-modules.json"
BINDINGS_FILE: Final = Path("items") / "artifacts" / "dmw-process-ontology-bindings.json"
HELD_FILES: Final = tuple(
    Path("items") / "ontology-modules" / name for name in ("prov-o.ttl", "p-plan.ttl", "skos.ttl")
)
LATER_FILES: Final = (Path("items") / "shapes" / "ontology-quality-shapes.ttl",)
"""Items made after the pins: the quality shapes (01a2587d, after the pins' 01a25845) judge
the SKOS terms the drafts use as declared only where SKOS is held."""
DMW_REPOSITORY: Final = "https://github.com/HisQu/datamodel-workflow"
PROCESS_PATH: Final = "server/src/dmw/content/process/graph/dmw-process.ttl"
TERMS_PATH: Final = "server/src/dmw/kernel/dmw-terms.ttl"
PROCESS_DRAFT: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
TERMS_DRAFT: Final = "01a1812f-c444-7725-a8a7-438d52a62dd8"
HELD_IMPORTS: Final = {
    "01a25f84-69e7-727a-b1ca-c7736ef0bca6": ("namespace/prov-o.ttl", None),
    "01a25f84-69e8-7672-a95f-052c1a9e9af2": ("P-PLAN/p-plan.owl", None),
}
"""PROV-O and P-Plan, which the process ontology imports: held unchanged at their published
files and followed on no branch, so the background check never reads their repositories."""
PINS: Final = "01a25845-275d-7201-a033-e0003365f2f8"
BINDINGS: Final = "01a18133-0fa7-74d5-8adb-33191a40d0a9"
PROJECT: Final = "DMW process ontology"
UPSTREAM_CHANGE: Final = b'\ndmwp:Workflow skos:altLabel "plan of steps"@en , "Schrittplan"@de .\n'
"""A change made in the repository, as a coder writes it."""
DMW_CHANGE: Final = (
    "\n<https://w3id.org/hisqu/dmw/process#StepDefinition> "
    '<http://www.w3.org/2004/02/skos/core#altLabel> "unit of work"@en , "Arbeitseinheit"@de .\n'
)
"""A change made in the project, as a curator writes it."""


def _seed_copy(directory: Path, repository: str, *, pinned: bool) -> Path:
    """The seed with `repository` for DMW's own; without its pins (`pinned` false), as an
    installation loaded it before them, and so without the vocabularies the pins bring, which
    only the pins make held (package held-imports), and without the items made after them."""
    seed = directory / ("pinned" if pinned else "before-pins") / SEED.name
    shutil.copytree(SEED, seed)
    pins = seed / PINS_FILE
    if not pinned:
        pins.unlink()
        for absent in (*HELD_FILES, *LATER_FILES):
            (seed / absent).unlink()
        bindings = json.loads((seed / BINDINGS_FILE).read_bytes())
        del bindings["content"]["roles"]["upstream_modules"]
        (seed / BINDINGS_FILE).write_bytes(readable_json_bytes(bindings))
        return seed
    pins.write_bytes(pins.read_bytes().replace(DMW_REPOSITORY.encode(), repository.encode()))
    return seed


def _local_settings(directory: Path) -> DmwSettings:
    settings = mongo_test_settings(directory)
    hosting = settings.content.hosting.model_copy(update={"allow_local_mirrors": True})
    return settings.model_copy(
        update={"content": settings.content.model_copy(update={"hosting": hosting})}
    )


def _resources(client: TestClient) -> ApplicationResources:
    resources = client.app_state[APPLICATION_RESOURCES_STATE_KEY]
    assert isinstance(resources, ApplicationResources)
    return resources


def _reference(api: DmwApiClient, project_id: str, item_id: str) -> str:
    reference = api.item_reference(project_id, item_id)
    assert reference is not None
    return reference


def _pins(api: DmwApiClient, project_id: str) -> UpstreamModules:
    reference = api.item_reference(project_id, PINS)
    assert reference is not None
    content = read_item_file(api.item_file(reference)).content
    return UpstreamModules.model_validate(content.content)  # type: ignore[union-attr]


def _followed(client: TestClient) -> tuple[ChangeSetView, ...]:
    """One background check of every project's followed repositories, as the server runs it."""
    resources = _resources(client)
    assert client.portal is not None
    return client.portal.call(follow_upstream_modules, resources.accounts, resources.content)


def _ours(proposals: tuple[ChangeSetView, ...], project_id: str) -> ChangeSetView:
    (proposal,) = (p for p in proposals if str(p.project_id) == project_id)
    return proposal


def _turtle_of(api: DmwApiClient, project_id: str, item_id: str) -> str:
    reference = api.item_reference(project_id, item_id)
    assert reference is not None
    return api.item_file(reference).decode()


def _pinned_on_reload(
    api: DmwApiClient, user: SignedInUser, tmp_path: Path, repository: str
) -> str:
    """An installation seeded before the pins loads the seed again: each pin names its draft as
    the project holds it, and the bindings bind the pins in the change set that adds them with
    the vocabularies they make held (package held-imports), so its checks never judge those;
    a further load changes nothing."""
    before = read_process_seed(_seed_copy(tmp_path, repository, pinned=False))
    project_id = seed_processes(api, before, project_name=PROJECT, user=user).project_id
    assert api.item_reference(project_id, PINS) is None
    pinned = read_process_seed(_seed_copy(tmp_path, repository, pinned=True))
    report = seed_processes(api, pinned, project_name=PROJECT, user=user).draft_pins
    assert report is not None
    assert (set(report.recorded), report.edited, report.bound) == (
        {PROCESS_DRAFT, TERMS_DRAFT},
        (),
        False,
    )
    bindings = read_item_file(api.item_file(_reference(api, project_id, BINDINGS))).content
    assert isinstance(bindings, ArtifactContent)
    assert ProjectBindings.model_validate(bindings.content).roles["upstream_modules"] == PINS
    pins = _pins(api, project_id)
    assert {p.module: (p.path, p.ref) for p in pins.modules} == {
        PROCESS_DRAFT: (PROCESS_PATH, "v2"),
        TERMS_DRAFT: (TERMS_PATH, "v2"),
        **HELD_IMPORTS,
    }
    assert all(p.item_sha256 is not None for p in pins.modules)
    again = seed_processes(api, pinned, project_name=PROJECT, user=user).draft_pins
    assert again is not None
    assert (again.recorded, again.bound, again.change_set_id) == ((), False, None)
    return project_id


def _stored_sha256(api: DmwApiClient, project_id: str, item_id: str) -> str:
    reference = api.item_reference(project_id, item_id)
    assert reference is not None
    return hashlib.sha256(api.item_file(reference)).hexdigest()


def _curated(api: DmwApiClient, project_id: str) -> ChangeSetHead:
    """A curator's change to the process draft, reviewed and merged."""
    reference = api.item_reference(project_id, PROCESS_DRAFT)
    assert reference is not None
    draft = read_item_file(api.item_file(reference) + DMW_CHANGE.encode())
    edit: JsonValue = {
        "operation": "replace",
        "item_id": PROCESS_DRAFT,
        "content": draft.content.model_dump(mode="json", by_alias=True),
        "based_on": reference.split("@")[1],
    }
    curated = api.propose_change_set(project_id, "A fictional curator's label", [edit])
    merge_loader_change_set(api, curated.change_set.change_set_id, "Fictional review.")
    return curated


def _prepared(
    client: TestClient, project_id: str, curated: ChangeSetHead
) -> PreparedUpstreamChange | None:
    """The draft pull request module B prepares for the merged change set."""
    assert client.portal is not None
    return client.portal.call(
        partial(
            _resources(client).content.upstream_proposals.prepare,
            project_id=ProjectId.parse(project_id),
            change_set_id=ChangeSetId.parse(curated.change_set.change_set_id),
            reviewed_head=curated.head,
            thread_id="fictional-thread",
            person=None,
        )
    )


def test_the_projects_drafts_follow_dmws_own_files_and_go_back_as_a_patch(
    tmp_path: Path, shipped_library_world: ShippedLibraryWorld
) -> None:
    process = released_ontology("dmw-process").turtle
    terms = released_ontology("dmw-terms").turtle
    upstream = GitUpstream(tmp_path / "upstream")
    repository = Path(upstream.remote).as_uri()
    changed = process + UPSTREAM_CHANGE
    settings = _local_settings(tmp_path)
    try:
        shipped_library_world.installed.copy_into(settings, tmp_path)
        with _installing(settings, tmp_path, LIBRARY) as client:
            assert shipped_load_outcome(client, _log_in_headers(client))["state"] == "installed"
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            project_id = _pinned_on_reload(api, user, tmp_path, repository)

            # The first check brings the pins to the branch, which holds the files shipped; from
            # then on each draft is its pinned commit's file as imported (the pin's item hash).
            first = upstream.commit("v2", {PROCESS_PATH: process, TERMS_PATH: terms})
            caught_up = _ours(_followed(client), project_id)
            merge_loader_change_set(api, str(caught_up.record.change_set_id), "Fictional.")
            aligned = [p for p in _pins(api, project_id).modules if p.ref == "v2"]
            assert {p.commit for p in aligned} == {str(first)}
            assert {p.module: p.item_sha256 for p in aligned} == {
                draft: _stored_sha256(api, project_id, draft)
                for draft in (PROCESS_DRAFT, TERMS_DRAFT)
            }

            # (a) A commit to the followed file becomes a proposed change set in the project.
            second = upstream.commit("v2", {PROCESS_PATH: changed})
            proposal = _ours(_followed(client), project_id)
            assert {str(item.item_id) for item in proposal.diff.items} == {PROCESS_DRAFT, PINS}
            merge_loader_change_set(api, str(proposal.record.change_set_id), "Fictional.")
            assert '"Schrittplan"@de' in _turtle_of(api, project_id, PROCESS_DRAFT)
            moved = _pins(api, project_id).pin_of(PROCESS_DRAFT)
            assert moved is not None
            assert moved.commit == str(second)

            # (b) A change reviewed and merged in the project goes back as exactly that change.
            curated = _curated(api, project_id)
            prepared = _prepared(client, project_id, curated)
    finally:
        release_test_database(settings)

    assert prepared is not None
    assert (prepared.repository, prepared.base_branch) == (repository, "v2")
    assert prepared.base_commit == str(second)
    assert prepared.branch == f"dmw/change-set-{curated.change_set.change_set_id}"
    (file,) = prepared.files
    assert (file.path, file.moved, file.relaid) == (PROCESS_PATH, False, ())
    _assert_folded_into_step_definition(changed.decode(), file.content.decode())


def _assert_folded_into_step_definition(changed: str, patch: str) -> None:
    """Folded into StepDefinition's own statement, no statement of its own: its subject lines
    stay as many, and each changed line is its original with ` ;` (a new predicate) or ` ,`
    (more objects) and the continuation inserted before its closing `.`, every byte kept."""
    original, patched = changed.splitlines(), patch.splitlines()
    opcodes = difflib.SequenceMatcher(a=original, b=patched, autojunk=False).get_opcodes()
    subject_lines = [
        sum(line.startswith("dmwp:StepDefinition ") for line in text)
        for text in (original, patched)
    ]
    assert subject_lines[0] == subject_lines[1]
    changes = [opcode for opcode in opcodes if opcode[0] != "equal"]
    assert changes
    assert {tag for tag, *_ in changes} == {"replace"}
    for _tag, a1, a2, b1, b2 in changes:
        (closing,) = original[a1:a2]
        before = closing.removesuffix(".").rstrip()
        assert closing == f"{before} ."
        folded = "\n".join(patched[b1:b2])
        assert folded.startswith((f"{before} ;\n", f"{before} ,\n"))
        assert folded.endswith(" .")
    inserted = " ".join(line for _tag, _a1, _a2, b1, b2 in changes for line in patched[b1:b2])
    assert '"unit of work"@en' in inserted
    assert '"Arbeitseinheit"@de' in inserted
