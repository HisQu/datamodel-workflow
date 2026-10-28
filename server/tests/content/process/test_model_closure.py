"""One pinned closure per content version (AR-04; M-3, M-4, F73; built provisionally,
awaiting acceptance): when the core is replaced through the seam, the process checks, the
type model and the agents' MCP tools all read the same replaced term. A core that lacks a
term the server writes is refused (M-4). Fictional content only."""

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
from dmw.content.public.reviews import ReferenceTermKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId, UserId
from tests.content.process.test_project_libraries import fictional_library, pinning_project
from tests.support import FakePins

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


async def _in_closure(
    content: ContentModule, version: CollectionVersionRef
) -> tuple[RdfGraphSource, ...]:
    """The process checks' model at `version`, as `check_runs.py` builds it."""
    context = content.model_closures._context  # noqa: SLF001 - the module's own context
    return await in_worker_thread(lambda: model_closure(context, version).process_sources())
