"""One pinned closure per content version (AR-04; M-3, M-4, F73; built provisionally,
awaiting acceptance): when the core is replaced through the seam, the process checks, the
type model and the agents' MCP tools all read the same replaced term. A `process` module that
is a version of the DMW process ontology is the closure's core, recognised by the ontology's
IRI; two different versions in one closure are refused, naming both. A `model` module that is
one is a draft under development, never the core (J-15 a). A core that lacks a term the server
writes is refused (M-4). The Data model page's view holds every module once, the core
included (D-08). Fictional content only."""

from __future__ import annotations

from dataclasses import dataclass, replace
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.api.mcp.tools.dmw_vocabularies import (
    ReadDmwTerm,
    ReadDmwTermInput,
    SearchDmwVocabulary,
    SearchDmwVocabularyInput,
)
from dmw.content.process.graph.ontology_core import CoreOrigin, OntologyCore
from dmw.content.process.graph.vocabulary import DMWP, read_process_vocabulary
from dmw.content.public.project import CheckedGraph, CreateItem, OntologyModuleContent
from dmw.content.public.reviews import ReferenceTermKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import ClosureView, model_closure
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId, UserId
from tests.content.process.test_project_libraries import (
    fictional_library,
    merged,
    pinning_project,
)
from tests.seeding.test_library_basis import older_core_turtle
from tests.support import FakeMergeRules, FakePins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.services.process.model_closure import ModelClosure
    from dmw.kernel.checks import RdfGraphSource
    from dmw.kernel.config import DmwSettings
    from dmw.kernel.refs import CollectionVersionRef
    from dmw.threads import ActiveTurn, LoadedThread, ThreadsModule

FICTIONAL: Final = "https://example.invalid/fictional/replacement#"
REPLACED_LABEL: Final = "Fictional replaced prompt"
PROMPT: Final = DMWP.term("Prompt").value
REPLACEMENT: Final = OntologyCore(
    CoreOrigin.PINNED,
    "fictional-replacement@1",
    read_process_vocabulary(
        DMWP.turtle
        + (
            f"\n<{PROMPT}> <http://www.w3.org/2000/01/rdf-schema#label> "
            f'"{REPLACED_LABEL}"@en ;\n'
            f"    <http://www.w3.org/2000/01/rdf-schema#subClassOf> <{FICTIONAL}Parent> .\n"
        ).encode()
    ),
)
"""The shipped ontology with one more label and one more parent for `dmwp:Prompt`: what a
permitted replacement (M-3) may change."""


RELEASE: Final = f'owl:versionInfo "{DMWP.version}"'
RDFS_SUBCLASS_OF: Final = "http://www.w3.org/2000/01/rdf-schema#subClassOf"


def _ontology_module(
    release: str,
    *,
    prefix: str = "dmwp",
    more: str = "",
    graph: CheckedGraph = CheckedGraph.PROCESS,
) -> OntologyModuleContent:
    """The shipped ontology as a project's module of `graph`, at `release`, its namespace
    spelt `prefix:`, with `more` Turtle added."""
    turtle = REPLACEMENT.vocabulary.turtle.decode()
    assert turtle.count(RELEASE) == 1
    turtle = turtle.replace(RELEASE, f'owl:versionInfo "{release}"').replace("dmwp:", f"{prefix}:")
    return OntologyModuleContent(
        kind="ontology_module",
        name=f"Fictional DMW process ontology {release}{more and ' (changed)'}",
        turtle=turtle + more,
        graph=graph,
    )


@dataclass
class _Cores:
    """The seam, filled with one core for every closure."""

    core_of_every_closure: OntologyCore

    def core(self, closure: ModelClosure) -> OntologyCore:  # noqa: ARG002 - one for all
        return self.core_of_every_closure


@pytest.fixture
def model_cores() -> _Cores:
    return _Cores(REPLACEMENT)


async def _project(content: ContentModule) -> CollectionVersionRef:
    library, version, _step, _flow = await fictional_library(content)
    project, _labels = await pinning_project(content, library, version)
    return await content.project_content.latest_version(project)


def _tool_context(
    content: ContentModule, settings: DmwSettings, version: CollectionVersionRef
) -> ToolContext:
    """Only what the vocabulary tools read: the Thread's content version and the settings."""
    loaded = SimpleNamespace(
        view=SimpleNamespace(bindings=SimpleNamespace(content_version=str(version)))
    )
    return ToolContext(
        content=content,
        threads=cast("ThreadsModule", SimpleNamespace(settings=settings.threads)),
        loaded=cast("LoadedThread", loaded),
        active=cast("ActiveTurn", SimpleNamespace(turn=SimpleNamespace(turn_id=TurnId.generate()))),
        principal=Principal(user_id=UserId.generate(), account_role=AccountRole.MEMBER),
        pins=FakePins(),
        merge_rules=FakeMergeRules(),
        settings=settings.threads.mcp_endpoint,
    )


@pytest.mark.asyncio
async def test_every_reader_reads_the_replaced_core(
    content_module: ContentModule, settings: DmwSettings
) -> None:
    version = await _project(content_module)

    # The process checks' model is the replaced core.
    sources = await _in_closure(content_module, version)
    assert sources[0].name == REPLACEMENT.reference
    assert sources[0].turtle == REPLACEMENT.vocabulary.turtle

    # The type model puts the type under the parent only the replacement states.
    types = await content_module.process_contracts.type_model(version)
    assert f"{FICTIONAL}Parent" in types.classes_of(PROMPT)

    # The agents' MCP tools find and read the same term as the replacement has it.
    context = _tool_context(content_module, settings, version)
    found = await SearchDmwVocabulary().run(
        context,
        SearchDmwVocabularyInput(query=REPLACED_LABEL, kinds=[ReferenceTermKind.CLASS]),
    )
    assert found.output.model_dump()["cards"][0]["iri"] == PROMPT
    read = await ReadDmwTerm().run(context, ReadDmwTermInput(iri=PROMPT))
    term = read.output.model_dump()["term"]
    assert f"{FICTIONAL}Parent" in {parent["iri"] for parent in term["parents"]}

    # So does the data type an agent reads with read_data_type.
    contract = await content_module.type_contracts.contract(version, PROMPT, limit=1)
    assert isinstance(contract.term, dict)
    assert contract.term["vocabulary_version"] == term["vocabulary_version"]


@pytest.mark.asyncio
async def test_a_core_lacking_a_term_the_server_writes_is_refused(
    content_module: ContentModule, model_cores: _Cores
) -> None:
    """M-4: an older basis must be updated before the process checks run on it."""
    version = await _project(content_module)
    older = replace(
        REPLACEMENT,
        vocabulary=replace(
            REPLACEMENT.vocabulary, declared=REPLACEMENT.vocabulary.declared - {"Prompt"}
        ),
    )
    model_cores.core_of_every_closure = older

    with pytest.raises(DmwError) as raised:
        await _in_closure(content_module, version)

    assert raised.value.code is ErrorCode.STORED_CONTENT_INVALID
    assert raised.value.details["missing_terms"] == "Prompt"


@pytest.mark.asyncio
async def test_a_pinned_library_with_an_older_core_names_the_update_that_waits(
    content_module: ContentModule, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M-4 and Johannes's O5, no dead end (the orchestrator, 3 Nov): where the older core is
    a pinned library's, the project waits for its DMW library update, and the refusal says so
    and what to do: a clear answer, never a server error."""
    older = OntologyModuleContent(
        kind="ontology_module",
        name="Fictional older DMW process ontology",
        turtle=older_core_turtle().decode(),
        graph=CheckedGraph.PROCESS,
    )
    with monkeypatch.context() as older_server:  # what an older server wrote
        older_server.setattr(
            "dmw.content.services.process.model_closure.missing_writer_terms",
            lambda _core: frozenset(),
        )
        library, _version, _step, _flow = await fictional_library(content_module)
        await merged(content_module, library, [CreateItem(older)])
        pinned = await content_module.project_content.latest_version(library)
        project, _labels = await pinning_project(content_module, library, pinned)
    version = await content_module.project_content.latest_version(project)

    with pytest.raises(DmwError) as raised:
        await _in_closure(content_module, version)

    assert raised.value.code is ErrorCode.DEFINITION_INVALID
    assert raised.value.details["rule"] == "dmw_library_update"
    assert raised.value.message == (
        "This project waits for its DMW library update; a curator merges it in Reviews."
    )


async def _in_closure(
    content: ContentModule, version: CollectionVersionRef
) -> tuple[RdfGraphSource, ...]:
    """The process checks' model at `version`, as `check_runs.py` builds it."""
    context = content.model_closures._context  # noqa: SLF001 - the module's own context
    return await in_worker_thread(lambda: model_closure(context, version).process_sources())


@pytest.mark.asyncio
async def test_a_module_declaring_the_process_ontology_is_the_core(
    content_module: ContentModule,
) -> None:
    """M-3: the project's own version of the ontology replaces the core the seam gives, and is
    not one of the closure's modules as well. It is read by its triples, whatever prefix
    spells its namespace."""
    library, version, _step, _flow = await fictional_library(content_module)
    project, _labels = await pinning_project(content_module, library, version)
    await merged(content_module, project, [CreateItem(_ontology_module("9.0.0", prefix="basis"))])
    latest = await content_module.project_content.latest_version(project)

    context = content_module.model_closures._context  # noqa: SLF001 - the module's own context
    closure = await in_worker_thread(lambda: model_closure(context, latest))
    sources = await in_worker_thread(closure.process_sources)

    assert (closure.core.origin, closure.core.vocabulary.version) == (CoreOrigin.PINNED, "9.0.0")
    assert sources[0].name == closure.core.reference
    assert closure.core.reference not in {str(module.reference) for module in closure.modules()}


@pytest.mark.asyncio
async def test_two_versions_of_the_process_ontology_in_one_closure_are_refused(
    content_module: ContentModule,
) -> None:
    """M6-4 b: a library pins one version and the project adds another. Neither wins by
    nearness: the change set's checks refuse it, naming both."""
    library, _version, _step, _flow = await fictional_library(content_module)
    await merged(content_module, library, [CreateItem(_ontology_module("9.0.0"))])
    pinned = await content_module.project_content.latest_version(library)
    project, _labels = await pinning_project(content_module, library, pinned)

    with pytest.raises(DmwError) as raised:
        await merged(content_module, project, [CreateItem(_ontology_module("9.1.0"))])

    assert raised.value.code is ErrorCode.STORED_CONTENT_INVALID
    details = raised.value.details
    assert (details["first_version"], details["second_version"]) == ("9.1.0", "9.0.0")
    assert str(details["first_module"]).startswith("the project's module")
    assert str(details["second_module"]).startswith(f"library {library}")


@pytest.mark.asyncio
async def test_two_graphs_naming_one_release_are_two_versions(
    content_module: ContentModule,
) -> None:
    """M6-4 b: a release label is no identity. The project's module adds an axiom under the
    library's label; it is refused, not read as a domain module."""
    library, _version, _step, _flow = await fictional_library(content_module)
    await merged(content_module, library, [CreateItem(_ontology_module("9.0.0"))])
    pinned = await content_module.project_content.latest_version(library)
    project, _labels = await pinning_project(content_module, library, pinned)
    changed = _ontology_module(
        "9.0.0",
        more=f"\n<{PROMPT}> <{RDFS_SUBCLASS_OF}> <{FICTIONAL}Other> .\n",
    )

    with pytest.raises(DmwError) as raised:
        await merged(content_module, project, [CreateItem(changed)])

    assert raised.value.code is ErrorCode.STORED_CONTENT_INVALID
    assert "differ though both name that release" in raised.value.message


@pytest.mark.asyncio
async def test_a_draft_of_the_ontology_is_the_model_under_test_beside_the_pinned_core(
    content_module: ContentModule,
) -> None:
    """J-15 a: a project develops the next version as a `model` module while it pins a
    library whose `process` module is the released one. The draft is no second core: the
    process checks read the release, the domain view reads the draft, and the whole view
    shows the draft, then the release once."""
    library, _version, _step, _flow = await fictional_library(content_module)
    await merged(content_module, library, [CreateItem(_ontology_module("9.0.0"))])
    pinned = await content_module.project_content.latest_version(library)
    project, _labels = await pinning_project(content_module, library, pinned)
    draft = _ontology_module(
        "9.1.0",
        more=f"\n<{PROMPT}> <{RDFS_SUBCLASS_OF}> <{FICTIONAL}Other> .\n",
        graph=CheckedGraph.MODEL,
    )
    await merged(content_module, project, [CreateItem(draft)])
    latest = await content_module.project_content.latest_version(project)

    context = content_module.model_closures._context  # noqa: SLF001 - the module's own context
    closure = await in_worker_thread(lambda: model_closure(context, latest))
    domain = await in_worker_thread(lambda: list(closure.view_modules(ClosureView.DOMAIN)))
    whole = await in_worker_thread(lambda: list(closure.view_modules(ClosureView.WHOLE)))

    assert (closure.core.origin, closure.core.vocabulary.version) == (CoreOrigin.PINNED, "9.0.0")
    assert [module.library for module in domain] == [None]
    assert [(module.graph, module.library is None) for module in whole] == [
        (CheckedGraph.MODEL, True),
        (CheckedGraph.PROCESS, False),
    ]
    assert str(whole[1].reference) == closure.core.reference
