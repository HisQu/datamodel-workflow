"""Live corpus grant and exact-revision checks at the worker boundary."""

from __future__ import annotations

import pytest
from gta.completion import CompletionRequest, CompletionService, Message, RetryPolicy
from gta.completion.errors import UnavailableError

from src.datamodel_workflow.application_settings import ApplicationSettings
from src.datamodel_workflow.connections.usage import MeteredAdapter
from src.datamodel_workflow.corpus.config import CorpusPolicy
from src.datamodel_workflow.corpus.models import CorpusReadAccessDenied
from src.datamodel_workflow.projects.config import ProjectConfig
from src.datamodel_workflow.projects.corpus_sources import installed_corpus_source
from src.datamodel_workflow.runtime.inputs import CurrentCorpusAccess, load_reference_materials
from src.datamodel_workflow.runtime.generation import AccessCheckedAdapter
from src.datamodel_workflow.threads.models import ThreadScope
from tests.support.corpus_imports import installed_scan_fixture

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_visible_historical_material_survives_correction_but_live_grant_revokes(
    disposable_mongo, monkeypatch: pytest.MonkeyPatch, tmp_path,
) -> None:
    config = ProjectConfig(corpus_policy=CorpusPolicy(read_user_ids=("operator",)))
    service = installed_corpus_source(config, disposable_mongo)
    first = await service.save(
        "letter", sections=("Alice petitioned",), expected_revision=None,
        operation_id="first", author_id="operator", reason="published source",
    )
    await service.save(
        "letter", sections=("Alice petitioned in 1712",),
        expected_revision=first.document.revision, operation_id="correction",
        author_id="operator", reason="correction",
    )
    policy_file = tmp_path / "project.yml"
    policy_file.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: [operator]\n", encoding="utf-8",
    )
    access = CurrentCorpusAccess(
        config, {"DMW_PROJECT_CONFIG": str(policy_file)}, disposable_mongo,
    )
    await access.require_frozen_sources("operator", (first.document,))

    async def database(_name: str):
        return disposable_mongo

    monkeypatch.setattr("MongoDBAPI.database_connector.get_db", database)
    material = await load_reference_materials(
        {"earlier": first.document}, (), ThreadScope(project_id="rg", owner_id="operator"),
        ApplicationSettings(project=config),
    )
    assert len(material) == 1
    assert material[0].document == first.document
    assert material[0].text == "Alice petitioned"

    policy_file.write_text(
        "project:\n  corpus_policy:\n    read_user_ids: []\n", encoding="utf-8",
    )
    with pytest.raises(CorpusReadAccessDenied, match="denied"):
        await access.require_frozen_sources("operator", (first.document,))



@pytest.mark.integration
@pytest.mark.asyncio
async def test_reviewed_source_exclusion_denies_frozen_revision(
    disposable_mongo, tmp_path,
) -> None:
    corpus, imports, config, seal = await installed_scan_fixture(disposable_mongo)
    original = await seal("original", [
        {"id": "a", "text": "Alice"}, {"id": "b", "text": "Earlier letter"},
    ])
    await imports.activate(corpus.scope, "alice", original["import_id"],
                           original["preview_sha256"])
    reference = (await corpus.repository.current(corpus.scope, "b")).document
    policy_file = tmp_path / "project.yml"
    policy_file.write_text(
        "project:\n  project_id: archive\n  corpus_id: sources\n"
        "  corpus_adapter: versioned\n  corpus_policy:\n"
        "    read_user_ids: [operator]\n", encoding="utf-8",
    )
    access = CurrentCorpusAccess(
        config, {"DMW_PROJECT_CONFIG": str(policy_file)}, disposable_mongo,
    )
    await access.require_frozen_sources("operator", (reference,))
    missing = await seal("missing", [{"id": "a", "text": "Alice"}])
    excluded = await imports.decide_absence(
        corpus.scope, "alice", missing["import_id"], operation_id="exclude-b",
        document_id="b", action="exclude", reason="Confirmed absent",
        expected_preview_sha256=missing["preview_sha256"],
    )
    await imports.activate(corpus.scope, "alice", missing["import_id"],
                           excluded["preview_sha256"])
    with pytest.raises(CorpusReadAccessDenied, match="visible"):
        await access.require_frozen_sources("operator", (reference,))


@pytest.mark.asyncio
async def test_live_access_denial_stops_gta_retry_before_usage_reservation() -> None:
    allowed = True
    provider_calls: list[CompletionRequest] = []
    reservations: list[str] = []

    class Provider:
        async def complete(self, request, credentials):
            nonlocal allowed
            provider_calls.append(request)
            allowed = False
            raise UnavailableError("temporary provider failure")

        async def close(self):
            pass

    class Usage:
        async def reserve(self, _owner, _connection, _provider, reservation,
                          _estimate, _maximum):
            reservations.append(reservation)

        async def finalize(self, _owner, _connection, _reservation, _usage):
            pass

    async def authorize() -> None:
        if not allowed:
            raise CorpusReadAccessDenied("corpus read access denied")

    adapter = AccessCheckedAdapter(
        MeteredAdapter(Provider(), Usage(), "operator", "connection"), authorize,
    )
    service = CompletionService(adapter, policy=RetryPolicy(
        max_attempts=2, initial_delay_seconds=0, max_delay_seconds=0,
    ))
    request = CompletionRequest(
        provider="test", model="test", messages=(Message(role="user", content="Work"),),
    )
    with pytest.raises(CorpusReadAccessDenied):
        await service.complete(request)
    assert len(provider_calls) == len(reservations) == 1
