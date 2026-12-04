"""Spec (E4, orchestrator 2 Nov 20:26; WI-9.2 "vetted on a few Runs"): a tool step can read
the entries the Run was started on as a frozen scope, `{"selection": "bound"}`: the whole
documents of its selected entries, once each (in reference order, as for every scope), or
its subject's document when it selected none. A batch's own scope has no Run, so module B
refuses the form there. Fictional documents only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.corpus import CorpusImportRecord, CorpusImportRequest, ImportMode
from dmw.content.public.process import SourceScopeSelector
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef
from tests.content.fictional_corpora import REGISTER_SEGMENTATION

if TYPE_CHECKING:
    from dmw.threads.domain.settings import ThreadBindings
    from dmw.threads.frozen_scopes.models import FrozenScope
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

SELECTION = SourceScopeSelector.model_validate(
    {"kind": "source_scope", "version": 1, "scope": {"selection": "bound"}}
)


async def _three_vitae(world: World) -> dict[str, str]:
    """Three fictional vitae; each key's document version at the new corpus version."""
    old = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    imported = await world.content.corpora.import_documents(
        corpus_id=old.collection_id,
        request=CorpusImportRequest(
            records=tuple(
                CorpusImportRecord(key=key, text=f"Invented {key}.\n1. A petition.")
                for key in ("vita-a", "vita-b", "vita-c")
            ),
            mode=ImportMode.REPLACE_ALL,
            segmentation=REGISTER_SEGMENTATION,
        ),
        expected_version=old.commit,
        actor=world.host,
    )
    world.bindings = world.bindings.model_copy(
        update={"corpus_version": str(imported.version), "subject": None}
    )
    return {
        opened.document.key: str(opened.reference)
        async for opened in world.content.corpora.iter_documents(imported.version)
    }


async def _units(world: World, bindings: ThreadBindings) -> list[tuple[str, str]]:
    frozen: FrozenScope = await world.threads.source_inputs.freeze(SELECTION, bindings)
    page = await world.threads.source_inputs.page(frozen, offset=0, limit=10)
    return [(unit.unit, unit.kind) for unit in page.units]


async def test_the_selection_freezes_the_selected_vitae_as_whole_documents(
    processes_world: World,
) -> None:
    """A selected document and a regest of another: both whole documents, the third not."""
    world = processes_world
    vitae = await _three_vitae(world)
    selected = world.bindings.model_copy(
        update={
            "subject": vitae["vita-b"],
            "selection": (vitae["vita-b"], f"{vitae['vita-a']}#regest.1"),
        }
    )

    units = await _units(world, selected)

    assert sorted(units) == sorted([(vitae["vita-a"], "document"), (vitae["vita-b"], "document")])


async def test_without_a_selection_the_subject_is_the_scope(processes_world: World) -> None:
    world = processes_world
    vitae = await _three_vitae(world)

    units = await _units(world, world.bindings.model_copy(update={"subject": vitae["vita-c"]}))

    assert units == [(vitae["vita-c"], "document")]


async def test_a_run_on_no_entry_has_no_selection_to_freeze(processes_world: World) -> None:
    world = processes_world
    await _three_vitae(world)

    with pytest.raises(DmwError) as refused:
        await _units(world, world.bindings.model_copy(update={"subject": None, "selection": ()}))

    assert refused.value.code is ErrorCode.DEFINITION_INVALID


async def test_a_batch_scope_has_no_run_so_no_selection(processes_world: World) -> None:
    world = processes_world
    await _three_vitae(world)

    with pytest.raises(DmwError) as refused:
        await world.content.source_scopes.resolve(
            CollectionVersionRef.parse(str(world.bindings.corpus_version)),
            SELECTION.scope,
            maximum_units=10,
        )

    assert refused.value.code is ErrorCode.DEFINITION_INVALID
    assert "selection" in str(refused.value)
