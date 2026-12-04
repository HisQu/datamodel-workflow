"""What an upstream import writes (design: Daniel's ontology loop, gap 4; built provisionally
2026-11-30): the branch the pins follow, every pinned file that changed in its own item, and
pins that never carry a credential; an edit made in DMW that the new commit lacks is never
dropped. All data is fictional; the upstream is a local repository."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.bindings import ModuleKind
from dmw.content.public.project import (
    CreateItem,
    FewShotExampleContent,
    ItemContent,
    ReplaceItem,
)
from dmw.content.term_alignment.upstream_modules import UPSTREAM_MODULES_ROLE
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId
from tests.content.process.test_project_libraries import bindings_artifact, merged
from tests.content.term_alignment.upstream_follow_support import (
    CHAPTER,
    FEAST,
    GUIDE,
    GUIDE_PATH,
    HEAD,
    PATH,
    _asked,
    _followed,
    _guide,
    _merge,
    _module,
    _pin,
    _pinned_project,
    _pins,
    _sha,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule

pytestmark = pytest.mark.asyncio

EXAMPLE_PATH: Final = "src/mockup/vita.ttl"
RULE_TWO: Final = "\nRule 2: the head names the supplicant.\n"
VITA: Final = (
    "<https://example.invalid/fictional/data#Vita> "
    "a <https://example.invalid/fictional/core#Office> .\n"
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
