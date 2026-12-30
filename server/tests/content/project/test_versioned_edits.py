"""Edits that name the version they were made on (mcp-endpoint.md, Tools): a stale
replacement is a typed conflict, and a triple patch changes exactly its triples or
nothing."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    PatchRdfItem,
    ProjectItemKind,
    RdfItemVersion,
    RemoveItem,
    ReplaceItem,
)
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import n_triples_line
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from tests.fictional_ontologies import CORE_TURTLE, FICTIONAL_NAMESPACE
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView, CheckRun
    from dmw.kernel.ids import ChangeSetId
    from dmw.kernel.refs import GitObjectId, VersionRef

EDITOR: Final = UserId.generate()
EX: Final = FICTIONAL_NAMESPACE
OWL: Final = "http://www.w3.org/2002/07/owl#"
RDF_TYPE: Final = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
RDFS: Final = "http://www.w3.org/2000/01/rdf-schema#"

pytestmark = pytest.mark.asyncio


async def _triples(content_module: ContentModule, reference: VersionRef) -> set[str]:
    """The item version's canonical triples in N-Triples syntax."""
    opened = await content_module.project_content.open_item(reference)
    assert isinstance(opened, RdfItemVersion)
    parsed = OxigraphRdfSyntax().parse_turtle(opened.turtle.encode(), maximum_triples=1000)
    return {n_triples_line(triple) for triple in parsed.triples}


async def _with_core_module(content_module: ContentModule) -> tuple[ChangeSetView, VersionRef]:
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add the fictional core",
        edits=[
            CreateItem(
                OntologyModuleContent(
                    kind="ontology_module", name="Fictional core", turtle=CORE_TURTLE
                )
            )
        ],
        actor=EDITOR,
        admit_pins=admit_any_pins,
    )
    (item,) = view.diff.items
    assert item.new is not None
    return view, item.new


async def test_replacing_on_a_stale_version_is_a_conflict_naming_the_current_one(
    content_module: ContentModule,
) -> None:
    view, first = await _with_core_module(content_module)
    service = content_module.project_change_sets
    renamed = OntologyModuleContent(
        kind="ontology_module", name="Fictional core, renamed", turtle=CORE_TURTLE
    )
    view = await service.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[ReplaceItem(item_id=first.item_id, content=renamed, based_on=first.version)],
        actor=EDITOR,
        admit_pins=admit_any_pins,
    )
    (current,) = (item.new for item in view.diff.items)

    for stale_edit in (
        ReplaceItem(item_id=first.item_id, content=renamed, based_on=first.version),
        RemoveItem(
            kind=ProjectItemKind.ONTOLOGY_MODULE, item_id=first.item_id, based_on=first.version
        ),
    ):
        with pytest.raises(DmwError) as conflict:
            await service.commit_item_edits(
                view.record.change_set_id,
                expected_head=view.diff.head,
                edits=[stale_edit],
                actor=EDITOR,
                admit_pins=admit_any_pins,
            )
        assert conflict.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
        assert conflict.value.details["current_version"] == str(current)


@pytest.mark.parametrize("write", ["commit", "proposal", "repeated proposal"])
async def test_an_answer_names_the_head_its_write_left_though_another_commit_came_before_it(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch, write: str
) -> None:
    """Spec: content.md D-17: a form takes only what it wrote itself for its own, so the
    answer says which head that is, also where the head shown is someone else's by then."""
    service = content_module.project_change_sets
    original = type(service).run_checks
    commit = partial(service.commit_item_edits, actor=EDITOR, admit_pins=admit_any_pins)
    own_heads: list[GitObjectId | None] = []

    def prompt(name: str) -> CreateItem:
        return CreateItem(PromptContent(kind="prompt", name=name, text="Fictional"))

    async def someone_commits(change_set_id: ChangeSetId) -> None:
        head = await content_module.change_sets.change_set_head(change_set_id)
        assert head is not None
        own_heads.append(head)
        await commit(change_set_id, expected_head=head, edits=[prompt("Other")], run_checks=False)

    async def checks(
        _service: object, change_set_id: ChangeSetId, **_selection: object
    ) -> CheckRun | None:
        if not own_heads:
            await someone_commits(change_set_id)
        return await original(service, change_set_id)

    propose = partial(
        service.propose_change_set,
        project_id=ProjectId.generate(),
        title="Fictional",
        edits=[prompt("Own")],
        actor=EDITOR,
        client_key="again" if write == "repeated proposal" else None,
        admit_pins=admit_any_pins,
    )
    before = None if write == "proposal" else await propose()
    if before is not None and write == "repeated proposal":
        await someone_commits(before.record.change_set_id)
    monkeypatch.setattr(type(service), "run_checks", checks)
    if before is not None and write == "commit":
        edits = [prompt("Own, too")]
        answer = await commit(
            before.record.change_set_id, expected_head=before.diff.head, edits=edits
        )
    else:
        answer = await propose()
    # Under its key again, a proposal writes nothing: the change set may be another tab's.
    assert answer.written_head == (None if write == "repeated proposal" else own_heads[0])
    assert answer.diff.head != own_heads[0]
    assert (await service.change_set_view(answer.record.change_set_id)).written_head is None


async def test_triple_patch_adds_and_removes_exactly_its_triples(
    content_module: ContentModule,
) -> None:
    view, module = await _with_core_module(content_module)

    patched = await content_module.project_change_sets.commit_item_edits(
        view.record.change_set_id,
        expected_head=view.diff.head,
        edits=[
            PatchRdfItem(
                kind=ProjectItemKind.ONTOLOGY_MODULE,
                item_id=module.item_id,
                based_on=module.version,
                add_turtle="ex:Abbey a owl:Class ; rdfs:subClassOf ex:Monastery ; "
                'rdfs:label "Abbey"@en .',
                # The restriction is matched whole, whatever its blank node is called here.
                remove_turtle="ex:Monk rdfs:subClassOf [ a owl:Restriction ; "
                "owl:onProperty ex:livesIn ; owl:someValuesFrom ex:Monastery ] .",
            )
        ],
        actor=EDITOR,
        admit_pins=admit_any_pins,
    )

    (item,) = patched.diff.items
    assert item.new is not None
    before = await _triples(content_module, module)
    after = await _triples(content_module, item.new)
    assert after - before == {
        f"<{EX}Abbey> {RDF_TYPE} <{OWL}Class> .",
        f'<{EX}Abbey> <{RDFS}label> "Abbey"@en .',
        f"<{EX}Abbey> <{RDFS}subClassOf> <{EX}Monastery> .",
    }
    removed = before - after
    assert len(removed) == 4  # the restriction's three triples and the link to it
    assert f"<{EX}Monk> <{RDFS}subClassOf> <{EX}Person> ." not in removed


async def test_patch_against_another_base_or_removing_absent_triples_writes_nothing(
    content_module: ContentModule,
) -> None:
    view, module = await _with_core_module(content_module)
    service = content_module.project_change_sets
    other_base = "0" * 39 + "1"  # a well-formed blob ID the item never had

    for patch, code in (
        (
            PatchRdfItem(
                kind=ProjectItemKind.ONTOLOGY_MODULE,
                item_id=module.item_id,
                based_on=type(module.version)(other_base),
                add_turtle="ex:Abbey a owl:Class .",
                remove_turtle="",
            ),
            ErrorCode.CONTENT_VERSION_CONFLICT,
        ),
        (
            PatchRdfItem(
                kind=ProjectItemKind.ONTOLOGY_MODULE,
                item_id=module.item_id,
                based_on=module.version,
                add_turtle="",
                remove_turtle="ex:Monk rdfs:subClassOf ex:Monastery .",
            ),
            ErrorCode.INVALID_VALUE,
        ),
    ):
        with pytest.raises(DmwError) as refused:
            await service.commit_item_edits(
                view.record.change_set_id,
                expected_head=view.diff.head,
                edits=[patch],
                actor=EDITOR,
                admit_pins=admit_any_pins,
            )
        assert refused.value.code is code
    unchanged = await service.change_set_view(view.record.change_set_id)
    assert unchanged.diff.head == view.diff.head
