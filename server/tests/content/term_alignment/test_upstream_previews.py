"""An import's dry run says, before anyone starts the import, what it would change, break and be
refused for, and opens nothing (#289): the module's release, the terms the new version removes,
the items that name them, and the document view terms its merge would refuse (#283). It reads
the version as the import does, so a version the pins name already has nothing to say. All data
is fictional; the upstream is a local repository."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.conflicts.model import (
    ConflictFinding,
    ConflictLevel,
    ConflictOutcome,
    FindingItem,
    FindingKind,
    TermChangeKind,
)
from dmw.content.public.process import ArtifactContent
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.content.services.project.upstream_previews import broken_items
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import GitObjectId, VersionRef
from tests.content.term_alignment.upstream_follow_support import (
    PATH,
    PERSON,
    _pinned_project,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from pathlib import Path

    from dmw.content import ContentModule

CORE: Final = "https://example.invalid/fictional/core#"
NEW: Final = (
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
    f'<{CORE}Chapter> a owl:Class ; rdfs:label "Chapter"@en .\n'
)
"""The new upstream version: the class `Office` is gone, `Chapter` is new."""


def _view() -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional document view",
            "media_type": "application/json",
            "schema": "dmw-abox-view/1",
            "derived_from": [],
            "content": {"evidence": {"classes": [f"{CORE}Office"]}},
        }
    )


@pytest.mark.asyncio
async def test_a_dry_run_names_what_the_import_would_break_and_opens_nothing(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    view = ItemId.generate()
    project, module = await _pinned_project(
        content_module,
        upstream,
        beside=[CreateItem(_view(), item_id=view)],
        roles={"abox_view": str(view)},
    )
    newest = upstream.commit("main", {PATH: NEW.encode()})
    version = await content_module.project_content.latest_version(project)
    sets_before = await content_module.project_change_sets.list_change_sets(
        project, state=None, limit=50
    )

    preview = await content_module.upstream_previews.preview(project, version, "", person=PERSON)

    assert preview is not None
    assert preview.commit == str(newest)
    [update] = preview.module_updates
    assert (update.module, update.new_commit) == (str(module), str(newest))
    removed = [
        change.iri for change in preview.term_changes if TermChangeKind.REMOVED in change.kinds
    ]
    assert removed == [f"{CORE}Office"]
    [broken] = preview.broken
    assert (broken.item.item_id, broken.terms, broken.renamed_to) == (
        view,
        (f"{CORE}Office",),
        (None,),
    )
    assert [(block.problem.path, block.term) for block in preview.document_view] == [
        ("abox_view.evidence.classes.0", f"{CORE}Office")
    ]
    sets_after = await content_module.project_change_sets.list_change_sets(
        project, state=None, limit=50
    )
    assert len(sets_after) == len(sets_before), "a dry run proposes nothing"


@pytest.mark.asyncio
async def test_a_version_the_pins_name_already_has_nothing_to_preview(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module = await _pinned_project(content_module, upstream)
    version = await content_module.project_content.latest_version(project)

    assert (
        await content_module.upstream_previews.preview(project, version, "", person=PERSON) is None
    )


def _item(name: str) -> FindingItem:
    item_id = ItemId.generate()
    return FindingItem(
        kind=ProjectItemKind.SKILL,
        item_id=item_id,
        name=name,
        reference=VersionRef(item_id=item_id, version=GitObjectId("b" * 40)),
    )


def _used(
    item: FindingItem, term: str, *kinds: TermChangeKind, renamed_to: str | None = None
) -> ConflictFinding:
    return ConflictFinding(
        level=ConflictLevel.CONFLICT,
        kind=FindingKind.TERM_USED,
        item=item,
        term=term,
        term_change_kinds=kinds,
        renamed_to=renamed_to,
        via=None,
        check_id=None,
    )


def test_what_breaks_is_what_the_import_leaves_naming_a_removed_term() -> None:
    """The import's own items are its change, not what it breaks; an item that only uses a term
    whose meaning changed is counted, for its review to list."""
    skill, guide, example, label_list = (
        _item("Extraction skill"),
        _item("Guide"),
        _item("Example"),
        _item("Labels"),
    )
    gone, renamed, changed = f"{CORE}Office", f"{CORE}Proxy", f"{CORE}Event"
    outcome = ConflictOutcome(
        term_changes=(),
        findings=(
            _used(skill, gone, TermChangeKind.REMOVED),
            _used(
                skill,
                renamed,
                TermChangeKind.REMOVED,
                TermChangeKind.RENAMED,
                renamed_to=f"{CORE}Attestation",
            ),
            _used(guide, changed, TermChangeKind.SIGNATURE_CHANGED),
            _used(example, gone, TermChangeKind.REMOVED),
            _used(label_list, changed, TermChangeKind.DEFINITION_CHANGED),
        ),
        counts={},
    )

    broken, other_uses = broken_items(outcome, {example.item_id})

    [one] = broken
    assert one.item == skill
    assert one.terms == (gone, renamed)
    assert one.renamed_to == (None, f"{CORE}Attestation")
    assert other_uses == 2
