"""One data type as a pinned closure has it (ADR-0032 D9; built provisionally, awaiting
acceptance): the contract names the exact module versions it read, and a library's later
version does not change what a project pinned to an earlier one reads. Fictional content
only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.workflows import InputBinding
from dmw.content.public.project import (
    CreateItem,
    OntologyModuleContent,
    ProjectItemKind,
    ReplaceItem,
)
from dmw.content.public.services import PrepareIntent, TypeStatus
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import fictional_library, merged, pinning_project

if TYPE_CHECKING:
    from dmw.content import ContentModule

EX: Final = "https://example.org/fictional/reports#"
DMWP: Final = "https://w3id.org/hisqu/dmw/process#"


def _module(label: str) -> OntologyModuleContent:
    return OntologyModuleContent(
        kind="ontology_module",
        name="Fictional report types",
        turtle=(
            f"@prefix dmwp: <{DMWP}> .\n"
            f"@prefix ex: <{EX}> .\n"
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
            f'ex:AnnualReport a owl:Class ; rdfs:label "{label}"@en ; '
            "rdfs:subClassOf dmwp:Document .\n"
        ),
    )


@pytest.mark.asyncio
async def test_the_contract_reads_the_module_versions_the_project_pins(
    content_module: ContentModule,
) -> None:
    library, _first, _step, _flow = await fictional_library(content_module)
    view = await merged(content_module, library, [CreateItem(_module("Annual report"))])
    module = VersionRef.parse(
        new_reference(view, ProjectItemKind.ONTOLOGY_MODULE, "Fictional report types")
    )
    pinned = await content_module.project_content.latest_version(library)
    project, _labels = await pinning_project(content_module, library, pinned)
    # The library moves on; the project still pins the version above.
    await merged(
        content_module,
        library,
        [
            ReplaceItem(
                item_id=module.item_id, content=_module("Yearly report"), based_on=module.version
            )
        ],
    )
    latest = await content_module.project_content.latest_version(project)

    contract = await content_module.type_contracts.contract(latest, f"{EX}AnnualReport", limit=5)

    assert contract.version == latest
    assert contract.status is TypeStatus.USABLE
    assert contract.defined_in == str(module)
    assert module in contract.modules
    assert contract.labels[f"{EX}AnnualReport"] == "Annual report"
    assert contract.lineage.base is BaseType.DOCUMENT
    assert BaseType.DOCUMENT.value in {found.iri for found in contract.lineage.classes}
    assert contract.core  # the core vocabulary versions read
    assert contract.representation is not None
    assert contract.representation.binding


@pytest.mark.asyncio
async def test_a_class_no_vocabulary_declares_is_unknown_and_has_no_term(
    content_module: ContentModule,
) -> None:
    library, version, _step, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)

    contract = await content_module.type_contracts.contract(latest, f"{EX}Invented", limit=5)

    assert contract.status is TypeStatus.UNKNOWN
    assert contract.term is None
    assert contract.lineage.classes == ()
    assert contract.filled_inputs == ()


@pytest.mark.asyncio
async def test_a_core_type_lists_the_pinned_ports_it_fills_with_every_alternative(
    content_module: ContentModule,
) -> None:
    library, version, step, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)

    contract = await content_module.type_contracts.contract(
        latest, BaseType.DOCUMENT.value, limit=50
    )

    assert contract.status is TypeStatus.USABLE
    assert isinstance(contract.term, dict)
    assert contract.term["iri"] == BaseType.DOCUMENT.value
    uses = [use for use in contract.filled_inputs if str(use.reference) == step]
    assert uses, "the library's pinned step takes a document"
    assert all(use.library == library for use in uses)
    assert contract.total_filled_inputs >= len(contract.filled_inputs)


@pytest.mark.asyncio
async def test_an_output_that_gives_a_list_of_the_type_gives_it(
    content_module: ContentModule,
) -> None:
    library, version, step, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    latest = await content_module.project_content.latest_version(project)

    contract = await content_module.type_contracts.contract(
        latest, BaseType.ANNOTATION.value, limit=50
    )

    giving = [use for use in contract.giving_outputs if str(use.reference) == step]
    assert giving, "the library's annotation step gives a list of annotations"
    assert any(alternative.many for use in giving for alternative in use.alternatives)


@pytest.mark.asyncio
async def test_the_workflows_that_give_a_type_are_named_whatever_they_start_from(
    content_module: ContentModule,
) -> None:
    # Spec: Johannes, 12 Nov 10:38 (todo 3.1.2): a Run whose steps its starter can't answer
    # says so before it starts, so whether a Workflow releases can't depend on what is at
    # hand. Preparing from nothing leaves out a Workflow that needs a document; this doesn't.
    library, version, _step, flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    # The project's own version of the library Workflow, which starts from a document, exports
    # its annotating step's result: it gives annotations.
    library_flow = await content_module.process_items.open_workflow(VersionRef.parse(flow))
    exports = {"annotations": InputBinding(from_step="annotate", part="result")}
    view = await merged(
        content_module, project, [CreateItem(library_flow.model_copy(update={"exports": exports}))]
    )
    own = new_reference(view, ProjectItemKind.WORKFLOW, library_flow.name)
    latest = await content_module.project_content.latest_version(project)
    made = BaseType.ANNOTATION.value
    from_nothing = PrepareIntent(
        version=latest, available=(), wanted_output=TypeRef(type=made), workflow=None, values={}
    )

    assert (await content_module.process_contracts.prepare(from_nothing)).workflows == ()
    giving = await content_module.type_contracts.workflows_giving(latest, made)
    assert [str(reference) for reference in giving] == [own]
    assert await content_module.type_contracts.workflows_giving(latest, f"{DMWP}Release") == ()
