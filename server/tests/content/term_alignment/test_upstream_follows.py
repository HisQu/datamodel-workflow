"""Pinned upstream modules follow their repository in the background (design: Daniel's
ontology loop, gap 4; built provisionally 2026-11-30): a new commit on the branch the pins
follow is proposed once for review, a commit the pins name is not, and an edit made in DMW
that the new commit lacks is never dropped. All data is fictional; the upstream is a local
repository."""

from __future__ import annotations

import asyncio
import hashlib
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import (
    CreateItem,
    FewShotExampleContent,
    ItemContent,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
    read_item_file,
)
from dmw.content.term_alignment.upstream_imports import (
    RequestedVersion,
    follow_key,
    legacy_follow_key,
)
from dmw.content.term_alignment.upstream_modules import (
    UPSTREAM_MODULES_ROLE,
    UPSTREAM_MODULES_SCHEMA,
    UpstreamModules,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.refs import VersionRef
from tests.content.conftest import settings_for
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import AUTHOR, bindings_artifact, merged
from tests.source_control.git_harness import GitUpstream
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.config import DmwSettings

pytestmark = pytest.mark.asyncio

INSTALLATION: Final = UserId.generate()
PERSON: Final = UserId.generate()
PATH: Final = "src/core.ttl"
HEAD: Final = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "<https://example.invalid/fictional/core#Office> a owl:Class .\n"
)
CHAPTER: Final = "<https://example.invalid/fictional/core#Chapter> a owl:Class .\n"
FEAST: Final = "<https://example.invalid/fictional/core#Feast> a owl:Class .\n"


@pytest.fixture
def settings(tmp_path: Path) -> DmwSettings:
    """The test settings, with a local repository allowed as the upstream."""
    base = settings_for(tmp_path)
    hosting = base.content.hosting.model_copy(update={"allow_local_mirrors": True})
    return base.model_copy(update={"content": base.content.model_copy(update={"hosting": hosting})})


def _module(turtle: str) -> OntologyModuleContent:
    return OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=turtle)


def _pin(
    module: ItemId, upstream: GitUpstream, commit: str, item_sha256: str | None, text: str = HEAD
) -> dict[str, str]:
    """A pin that follows `main` at `commit`, as an import writes it, with the stored item's
    hash, or as a pin written before item hashes, without."""
    return {
        "module": str(module),
        "repository": Path(upstream.remote).as_uri(),
        "commit": commit,
        "path": PATH,
        "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "ref": "main",
        **({} if item_sha256 is None else {"item_sha256": item_sha256}),
    }


def _pins(*pins: dict[str, str]) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Upstream modules",
            "description": "Where the fictional core comes from.",
            "media_type": "application/json",
            "schema": UPSTREAM_MODULES_SCHEMA,
            "derived_from": [],
            "content": {"modules": list(pins)},
        }
    )


async def _pinned_project(
    content: ContentModule, upstream: GitUpstream, *, item_hash: bool = True, text: str = HEAD
) -> tuple[ProjectId, ItemId]:
    """A project holding the upstream's file `text` as a module, pinned to its first
    commit."""
    first = upstream.commit("main", {PATH: text.encode()})
    project, module, pins = ProjectId.generate(), ItemId.generate(), ItemId.generate()
    view = await merged(content, project, [CreateItem(_module(text), item_id=module)])
    stored = await content.project_content.item_file(
        VersionRef.parse(new_reference(view, ProjectItemKind.ONTOLOGY_MODULE, "Fictional core"))
    )
    item_sha256 = hashlib.sha256(stored).hexdigest() if item_hash else None
    await merged(
        content,
        project,
        [CreateItem(_pins(_pin(module, upstream, str(first), item_sha256, text)), item_id=pins)],
    )
    roles = {UPSTREAM_MODULES_ROLE: str(pins)}
    await merged(content, project, [CreateItem(bindings_artifact(ModuleKind.PROJECT, roles=roles))])
    return project, module


async def _followed(content: ContentModule, project: ProjectId) -> ChangeSetView | None:
    """One background check of the project's one followed repository."""
    version = await content.project_content.latest_version(project)
    followed: tuple[RequestedVersion, ...] = await content.upstream_imports.followed(version)
    (repository,) = followed
    return await content.upstream_imports.proposed_update(
        project, version, repository, actor=INSTALLATION
    )


async def _merge(content: ContentModule, view: ChangeSetView) -> None:
    await content.change_sets.merge_change_set(
        view.record.change_set_id, reviewed_head=view.diff.head, actor=AUTHOR, reason="Fictional."
    )


async def test_a_new_commit_is_proposed_once_and_a_commit_the_pins_name_not_at_all(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)

    assert await _followed(content_module, project) is None, "the pins name main's commit"

    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    proposed = await _followed(content_module, project)
    again = await _followed(content_module, project)

    assert proposed is not None
    assert again is not None
    assert again.record.change_set_id == proposed.record.change_set_id, "one per commit"
    assert proposed.record.open_for_commits, "proposed for review, never merged"
    await _merge(content_module, proposed)
    assert await _followed(content_module, project) is None, "the pins name it now"


async def _asked(
    content: ContentModule, project: ProjectId, upstream: GitUpstream, ref: str = ""
) -> ChangeSetView | None:
    """A person's check from the data model page: the repository as shown, and a branch."""
    version = await content.project_content.latest_version(project)
    line = f"{Path(upstream.remote).as_uri()} {ref}".strip()
    return await content.upstream_imports.proposed_update(
        project, version, line, actor=PERSON, person=PERSON
    )


async def test_a_person_and_the_background_check_open_one_change_set_for_a_commit(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)

    assert await _asked(content_module, project, upstream) is None, "nothing new on main"

    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    asked = await _asked(content_module, project, upstream)
    background = await _followed(content_module, project)

    assert asked is not None
    assert background is not None
    assert background.record.change_set_id == asked.record.change_set_id, "one per commit"
    assert asked.record.opened_by == PERSON, "proposed by the person who asked"

    upstream.commit("main", {PATH: (HEAD + FEAST + CHAPTER).encode()})
    first = await _followed(content_module, project)
    later = await _asked(content_module, project, upstream)

    assert first is not None
    assert later is not None
    assert later.record.change_set_id == first.record.change_set_id, "the other way round"
    assert later.record.opened_by == INSTALLATION, "it stays the first proposer's"


async def test_a_person_and_the_background_check_asking_at_once_open_one_change_set(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)
    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})

    asked, background = await asyncio.gather(
        _asked(content_module, project, upstream), _followed(content_module, project)
    )

    assert asked is not None
    assert background is not None
    assert asked.record.change_set_id == background.record.change_set_id, (
        "one change set per commit, whoever reserves its key first"
    )


async def test_no_caller_proposes_under_the_key_an_import_proposed_under(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)
    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    asked = await _asked(content_module, project, upstream)
    assert asked is not None
    assert asked.record.client_key is not None

    with pytest.raises(DmwError) as refused:
        await content_module.project_change_sets.propose_change_set(
            project_id=project,
            title="Fictional change under the import's key",
            edits=[CreateItem(_module(HEAD + CHAPTER))],
            actor=PERSON,
            client_key=asked.record.client_key,
            admit_pins=admit_any_pins,
        )

    assert refused.value.code is ErrorCode.RESOURCE_ALREADY_EXISTS
    kept = await content_module.project_change_sets.change_set_view(asked.record.change_set_id)
    assert kept.diff.head == asked.diff.head, "the import's change set is untouched"


async def test_a_check_resumes_what_it_proposed_before_its_key_was_shared(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream)
    new = upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    pins = UpstreamModules.model_validate({"modules": [_pin(module, upstream, str(new), None)]})
    remote = Path(upstream.remote).as_uri()
    earlier = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional change the hourly check proposed before 2 Dec",
        edits=[CreateItem(_module(HEAD + CHAPTER))],
        actor=INSTALLATION,
        client_key=follow_key(pins, RequestedVersion(remote, "main"), str(new)),
        admit_pins=admit_any_pins,
    )

    resumed = await _followed(content_module, project)

    assert resumed is not None
    assert resumed.record.change_set_id == earlier.record.change_set_id, "not refused hourly"


async def test_a_proposal_open_before_keys_named_the_binding_is_resumed_only_for_that_binding(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """An import proposed before 3 Dec has a key without the binding: the next check resumes
    it while the pins bind what it bound; a file bound beside them makes a change set of its own."""
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream)
    new = upstream.commit("main", {PATH: (HEAD + FEAST).encode(), GUIDE_PATH: GUIDE.encode()})
    pins = UpstreamModules.model_validate({"modules": [_pin(module, upstream, str(new), None)]})
    earlier = await content_module.project_change_sets.propose_change_set(
        project_id=project,
        title="Fictional import the hourly check proposed on 2 Dec",
        edits=[CreateItem(_module(HEAD + CHAPTER))],
        actor=INSTALLATION,
        client_key=legacy_follow_key(
            pins, RequestedVersion(Path(upstream.remote).as_uri(), "main"), str(new)
        ),
        key_shared=True,
        admit_pins=admit_any_pins,
    )

    resumed = await _followed(content_module, project)
    await _bind_a_guide(content_module, project, upstream, str(new))
    bound = await _followed(content_module, project)

    assert resumed is not None
    assert resumed.record.change_set_id == earlier.record.change_set_id, "not doubled"
    assert bound is not None
    assert bound.record.change_set_id != earlier.record.change_set_id, "it lacks the guide"


async def _bind_a_guide(
    content: ContentModule, project: ProjectId, upstream: GitUpstream, first: str
) -> None:
    """A guide, held as upstream's commit `first` writes it, pinned beside the module: the
    branch doesn't move, only the binding."""
    guide = ItemId.generate()
    await merged(content, project, [CreateItem(_guide(GUIDE), item_id=guide)])
    version = await content.project_content.latest_version(project)
    references = content.project_content.iter_item_references(version, ProjectItemKind.ARTIFACT)
    async for reference in references:
        held = read_item_file(await content.project_content.item_file(reference))
        if getattr(held.content, "schema_name", None) == UPSTREAM_MODULES_SCHEMA:
            break
    else:
        pytest.fail("the project pins nothing")
    modules = UpstreamModules.model_validate(getattr(held.content, "content", None)).modules
    added = {**_pin(guide, upstream, first, None), "path": GUIDE_PATH, "sha256": _sha(GUIDE)}
    pins = _pins(*(p.model_dump(mode="json", exclude_none=True) for p in modules), added)
    await merged(content, project, [ReplaceItem(held.item_id, pins)])


async def test_a_person_chooses_the_branch_the_pins_follow_from_then_on(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module_id = await _pinned_project(content_module, upstream)
    upstream.commit("core", {PATH: HEAD.encode()})

    chosen = await _asked(content_module, project, upstream, "core")
    assert chosen is not None, "the same file on another branch still moves what they follow"
    await _merge(content_module, chosen)
    version = await content_module.project_content.latest_version(project)
    followed = await content_module.upstream_imports.followed(version)

    assert [found.ref for found in followed] == ["core"], "the background check reads it"
    assert await _asked(content_module, project, upstream) is None, "nothing new on core"


async def test_an_edit_made_in_dmw_is_never_dropped_and_moves_on_once_upstream_has_it(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream)
    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    imported = await _followed(content_module, project)
    assert imported is not None
    await _merge(content_module, imported)
    await merged(content_module, project, [ReplaceItem(module, _module(HEAD + FEAST + CHAPTER))])

    upstream.commit("main", {PATH: (HEAD + FEAST + "# a comment\n").encode()})
    with pytest.raises(DmwError) as refused:
        await _followed(content_module, project)
    upstream.commit("main", {PATH: (HEAD + CHAPTER + FEAST).encode()})
    taken = await _followed(content_module, project)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert (refused.value.details or {}).get("rule") == "local_edits"
    assert taken is not None, "upstream holds DMW's edit: the pins move on"


async def test_pins_without_an_item_hash_propose_nothing_that_could_drop_an_edit(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """Nothing made in DMW is lost on a guess: without the item as last imported, only a
    file that gives the stored item exactly is taken."""
    upstream = GitUpstream(tmp_path / "upstream")
    project, module = await _pinned_project(content_module, upstream, item_hash=False)
    await merged(content_module, project, [ReplaceItem(module, _module(HEAD + CHAPTER))])

    upstream.commit("main", {PATH: (HEAD + FEAST).encode()})
    with pytest.raises(DmwError) as refused:
        await _followed(content_module, project)
    upstream.commit("main", {PATH: (HEAD + CHAPTER).encode()})

    assert (refused.value.details or {}).get("rule") == "local_edits"
    assert await _followed(content_module, project) is not None, "upstream holds the edit"


GUIDE_PATH: Final = "src/guide/extraction.md"
EXAMPLE_PATH: Final = "src/mockup/vita.ttl"
GUIDE: Final = "# Fictional extraction guide\n\nRule 1: quote the words.\n"
RULE_TWO: Final = "\nRule 2: the head names the supplicant.\n"
VITA: Final = (
    "<https://example.invalid/fictional/data#Vita> "
    "a <https://example.invalid/fictional/core#Office> .\n"
)


def _guide(text: str) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional extraction guide",
            "media_type": "text/markdown",
            "schema": "markdown",
            "derived_from": [],
            "content": text,
        }
    )


def _example(turtle: str) -> FewShotExampleContent:
    return FewShotExampleContent(
        kind="few_shot_example",
        name="A fictional vita",
        input_text="Fictional head (supplic.).",
        source=None,
        output_turtle=turtle,
        notes="Kept by the import.",
        tags=(),
    )


async def test_one_import_proposes_every_pinned_file_that_changed_in_its_item(
    content_module: ContentModule, tmp_path: Path
) -> None:
    """A pin binds an upstream file to an item of any kind that takes one (Johannes, 3 Dec
    10:20: "daniel can change things in his repo and it reaches the DMW"): a commit that
    changes only the guide and a worked example proposes both, in their own items, in one
    change set, and leaves the unchanged module alone."""
    upstream = GitUpstream(tmp_path / "upstream")
    files = {PATH: HEAD, GUIDE_PATH: GUIDE, EXAMPLE_PATH: VITA}
    first = upstream.commit("main", {path: text.encode() for path, text in files.items()})
    project = ProjectId.generate()
    contents: dict[str, ItemContent] = {
        PATH: _module(HEAD),
        GUIDE_PATH: _guide(GUIDE),
        EXAMPLE_PATH: _example(VITA),
    }
    ids = {path: ItemId.generate() for path in contents}
    view = await merged(
        content_module,
        project,
        [CreateItem(content, item_id=ids[path]) for path, content in contents.items()],
    )
    pins = []
    for path in contents:
        (created,) = (item.new for item in view.diff.items if item.item_id == ids[path])
        assert created is not None
        stored = await content_module.project_content.item_file(created)
        pin = _pin(ids[path], upstream, str(first), hashlib.sha256(stored).hexdigest())
        pins.append({**pin, "path": path, "sha256": _sha(files[path])})
    pins_id = ItemId.generate()
    await merged(content_module, project, [CreateItem(_pins(*pins), item_id=pins_id)])
    roles = {UPSTREAM_MODULES_ROLE: str(pins_id)}
    await merged(
        content_module, project, [CreateItem(bindings_artifact(ModuleKind.PROJECT, roles=roles))]
    )

    added = VITA + VITA.replace("Vita", "Head")
    upstream.commit("main", {GUIDE_PATH: (GUIDE + RULE_TWO).encode(), EXAMPLE_PATH: added.encode()})
    proposed = await _followed(content_module, project)

    assert proposed is not None
    changed = {item.item_id: item.new for item in proposed.diff.items}
    assert set(changed) == {ids[GUIDE_PATH], ids[EXAMPLE_PATH], pins_id}, "the module stayed"
    await _merge(content_module, proposed)
    guide_version, example_version = changed[ids[GUIDE_PATH]], changed[ids[EXAMPLE_PATH]]
    assert guide_version is not None
    assert example_version is not None
    guide = await content_module.project_content.item_file(guide_version)
    example = await content_module.project_content.item_file(example_version)
    assert guide.decode().endswith(GUIDE + RULE_TWO), "the guide is the file, as written"
    assert "Head" in example.decode(), "the example's output is the new file"
    assert "Kept by the import." in example.decode(), "what the file doesn't hold stays"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize(
    ("change", "rule"),
    [
        (
            {"repository": "https://fictional-user:fictional-marker@example.invalid/a.git"},
            "plain_repository",
        ),
        (
            {"repository": "https://example.invalid/a.git?token=fictional-marker"},
            "plain_repository",
        ),
        ({"path": "src/other.ttl"}, "one_pin_per_module"),
    ],
)
async def test_pins_with_a_credential_or_two_pins_for_one_module_are_never_written(
    content_module: ContentModule, tmp_path: Path, change: dict[str, str], rule: str
) -> None:
    """Credentials come from external connections, and one module follows one file: a change
    set that writes such pins is refused, by its module, never naming the address. A changed
    path is a second pin beside the first; a changed repository replaces it."""
    upstream = GitUpstream(tmp_path / "upstream")
    first = upstream.commit("main", {PATH: HEAD.encode()})
    pin = _pin(ItemId.generate(), upstream, str(first), None)
    changed = {**pin, **change}
    pins = _pins(pin, changed) if rule == "one_pin_per_module" else _pins(changed)

    with pytest.raises(DmwError) as refused:
        await merged(content_module, ProjectId.generate(), [CreateItem(pins)])

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    assert (refused.value.details or {}).get("rule") == rule
    assert "fictional-marker" not in str(refused.value)
