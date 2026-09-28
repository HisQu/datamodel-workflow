"""Live corpus grant and exact-revision checks at the worker boundary."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from gta.completion import (
    CompletionRequest, CompletionResponse, CompletionService, Message, MockAdapter, RetryPolicy,
)
from gta.completion.errors import UnavailableError

from src.datamodel_workflow.application_settings import ApplicationSettings
from src.datamodel_workflow.connections.usage import MeteredAdapter
from src.datamodel_workflow.corpus.config import CorpusPolicy, CorpusSearchPolicy
from src.datamodel_workflow.corpus.models import CorpusReadAccessDenied, SourceRevision
from src.datamodel_workflow.corpus.search import CurrentSearchHit, CurrentSearchPage
from src.datamodel_workflow.generation.execution import RunBudget
from src.datamodel_workflow.generation.modelling import prepare_modelling, run_modelling
from src.datamodel_workflow.generation.modelling_inputs import PriorModellingProposal
from src.datamodel_workflow.generation.modelling_checkpoint import (
    _stage_reservations, make_checkpoint,
)
from src.datamodel_workflow.generation.modelling_output import (
    encode_modelling_result, restore_durable_stage,
)
from src.datamodel_workflow.generation.modelling_render import (
    _initial_artifacts, _values, render_modelling_stage_messages,
)
from src.datamodel_workflow.generation.pipelines import resolve_installed_pipeline
from src.datamodel_workflow.generation.prompts import bundled_cq_prompt, parse_prompt_set
from src.datamodel_workflow.projects.config import ProjectConfig
from src.datamodel_workflow.projects.corpus_sources import installed_corpus_source
from src.datamodel_workflow.runtime.inputs import CurrentCorpusAccess, load_reference_materials
from src.datamodel_workflow.runtime.generation import AccessCheckedAdapter, WorkflowExecutor
from src.datamodel_workflow.threads.worker import ExecutionContext
from src.datamodel_workflow.threads.models import ThreadScope
from tests.support.corpus_imports import installed_scan_fixture
from tests.support.modelling import (
    SOURCE, cq_response, modelling_inputs, search_output, search_prepared, source_document,
)

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.asyncio
async def test_scoped_search_rechecks_grant_and_exact_hits_before_reply(
    monkeypatch: pytest.MonkeyPatch, tmp_path,
) -> None:
    config = ProjectConfig(project_id="rg", corpus_id="corpus", corpus_adapter="versioned")
    profile = tmp_path / "project.yml"
    profile.write_text("project:\n  corpus_id: corpus\n  corpus_adapter: versioned\n"
                       "  corpus_policy:\n    read_user_ids: [owner]\n", encoding="utf-8")
    discovered = source_document("found", "Alice petitioned.")
    revision = SourceRevision(
        document=discovered.document, sections=(discovered.text,), parent=None,
        author_id="owner", reason="source", created_at=datetime.now(UTC),
    )
    page = CurrentSearchPage(
        hits=(CurrentSearchHit(revision, 1.0),), visibility_version=2,
        candidate_count=1, candidate_cap=200, incomplete=False, omission_reasons=(),
    )
    calls = []

    class Search:
        async def search_current(self, query, *, limit, policy):
            calls.append(("search", query, limit))
            return page

    monkeypatch.setattr("src.datamodel_workflow.runtime.inputs.installed_corpus_source",
                        lambda _config, _database: Search())
    access = CurrentCorpusAccess(config, {"DMW_PROJECT_CONFIG": str(profile)}, object())

    async def check(owner_id, references):
        access.require_read(owner_id, "rg", "corpus")
        calls.append(("frozen", references))

    monkeypatch.setattr(CurrentCorpusAccess, "require_frozen_sources",
                        lambda _self, owner_id, references: check(owner_id, references))
    assert await access.search_current("owner", "Alice", limit=5,
                                       policy=CorpusSearchPolicy()) == page
    assert calls == [("search", "Alice", 5), ("frozen", (discovered.document,))]
    profile.write_text("project:\n  corpus_id: corpus\n  corpus_adapter: versioned\n"
                       "  corpus_policy:\n    read_user_ids: []\n", encoding="utf-8")
    with pytest.raises(CorpusReadAccessDenied):
        await access.search_current("owner", "Alice", limit=5,
                                    policy=CorpusSearchPolicy())
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_worker_next_provider_dispatch_rechecks_newly_discovered_ref(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.datamodel_workflow.runtime import generation as runtime

    prepared = search_prepared()
    discovered = source_document("found", "Alice petitioned.")
    policy = prepared.inputs.corpus_search_policy
    assert policy is not None
    page = CurrentSearchPage(
        hits=(CurrentSearchHit(SourceRevision(
            document=discovered.document, sections=(discovered.text,), parent=None,
            author_id="owner", reason="source", created_at=datetime.now(UTC),
        ), 1.0),), visibility_version=3, candidate_count=1,
        candidate_cap=policy.candidate_cap, incomplete=False, omission_reasons=(),
    )
    checked = []

    class Access:
        installed = SimpleNamespace(project_id="rg", corpus_id="corpus")

        async def require_frozen_sources(self, _owner, references):
            checked.append(references)
            if discovered.document in references:
                raise CorpusReadAccessDenied("discovered source excluded")

        async def search_current(self, _owner, query, *, limit, policy):
            assert (query, limit) == ("Alice", policy.default_results)
            return page

    adapters = []
    original_adapter = runtime.MockAdapter

    def adapter(replies):
        created = original_adapter(replies)
        adapters.append(created)
        return created

    monkeypatch.setattr(runtime, "MockAdapter", adapter)

    async def run(_prepared, *, service, corpus_search, on_discovered, **_kwargs):
        receipt = await corpus_search("Alice", policy.default_results)
        on_discovered(tuple(hit.source.document for hit in receipt.hits))
        await service.complete(CompletionRequest(
            provider="test", model="test", messages=(Message(role="user", content="Continue"),),
        ))
        raise AssertionError("provider dispatch should be denied")

    monkeypatch.setattr(runtime, "run_modelling", run)
    with pytest.raises(CorpusReadAccessDenied):
        await WorkflowExecutor(1, corpus_access=Access())(
            prepared.model_dump(mode="json"), ExecutionContext("owner", "thread", "attempt", "claim"),
        )
    assert checked[0] == tuple(source.document for source in prepared.inputs.sources)
    assert discovered.document in checked[-1]
    assert adapters[0].requests == []


@pytest.mark.asyncio
async def test_worker_restored_search_checks_discovered_ref_before_deterministic_finish() -> None:
    prepared, output, discovered = await search_output()
    prompt = parse_prompt_set(prepared.prompt_yaml)
    stage = resolve_installed_pipeline(prompt, "datamodel")[0]
    saved = output.stages[0]
    result = restore_durable_stage(saved, max_triples=prepared.inputs.base.policy.max_triples)
    calls, tokens = _stage_reservations(
        saved, stage, prepared.inputs.max_output_tokens,
        search_policy=prepared.inputs.corpus_search_policy,
    )
    budget = RunBudget(prepared.inputs.max_total_provider_calls,
                       prepared.inputs.max_total_estimated_tokens)
    budget.restore_usage(calls, tokens)
    leaf = make_checkpoint(
        prepared, run_id="attempt", previous=None, stage=stage, result=result,
        artifacts_before=_initial_artifacts(prepared.inputs),
        rendered_messages=render_modelling_stage_messages(
            prompt, stage, prepared.inputs, _values(prepared.inputs),
            artifacts=_initial_artifacts(prepared.inputs),
        ), run_budget=budget,
    )
    checked = []

    class Access:
        async def require_frozen_sources(self, _owner, references):
            checked.append(references)
            if discovered.document in references:
                raise CorpusReadAccessDenied("discovered source excluded")

    async def unexpected_checkpoint(_leaf, _pause):
        raise AssertionError("completed search stage must not be saved again")

    with pytest.raises(CorpusReadAccessDenied):
        await WorkflowExecutor(1, corpus_access=Access())(
            prepared.model_dump(mode="json"),
            ExecutionContext("owner", "thread", "attempt", "claim", resume=(leaf,),
                             on_checkpoint=unexpected_checkpoint),
        )
    assert checked[0] == tuple(source.document for source in prepared.inputs.sources)
    assert discovered.document in checked[-1]


@pytest.mark.asyncio
async def test_worker_restored_nonsearch_prior_checks_access_before_deterministic_finish() -> None:
    inherited = source_document("inherited", "Alice appears in an older proposal.")
    inputs = modelling_inputs(
        correction="Continue the older proposal.",
        prior_proposal=PriorModellingProposal(
            artifact_ref="earlier/draft/1", evidence_documents=(inherited.document,),
        ),
    )
    prepared = prepare_modelling(inputs, prompt_yaml=bundled_cq_prompt(), source=SOURCE)
    async with CompletionService(MockAdapter([
        CompletionResponse(message=Message(role="assistant", content=cq_response())),
    ])) as completion:
        result = await run_modelling(prepared, service=completion)
    assert result.status == "proposed"
    saved = encode_modelling_result(prepared, result).stages[0]
    prompt = parse_prompt_set(prepared.prompt_yaml)
    stage = resolve_installed_pipeline(prompt, "datamodel")[0]
    calls, tokens = _stage_reservations(
        saved, stage, prepared.inputs.max_output_tokens,
    )
    budget = RunBudget(prepared.inputs.max_total_provider_calls,
                       prepared.inputs.max_total_estimated_tokens)
    budget.restore_usage(calls, tokens)
    leaf = make_checkpoint(
        prepared, run_id="attempt", previous=None, stage=stage,
        result=restore_durable_stage(saved,
                                     max_triples=prepared.inputs.base.policy.max_triples),
        artifacts_before=_initial_artifacts(prepared.inputs),
        rendered_messages=render_modelling_stage_messages(
            prompt, stage, prepared.inputs, _values(prepared.inputs),
            artifacts=_initial_artifacts(prepared.inputs),
        ), run_budget=budget,
    )
    checked = []

    class Access:
        async def require_frozen_sources(self, _owner, references):
            checked.append(references)
            assert inherited.document in references
            if len(checked) > 1:
                raise CorpusReadAccessDenied("inherited source excluded")

    async def unexpected_checkpoint(_leaf, _pause):
        raise AssertionError("completed stage must not be saved again")

    with pytest.raises(CorpusReadAccessDenied):
        await WorkflowExecutor(1, corpus_access=Access())(
            prepared.model_dump(mode="json"),
            ExecutionContext("owner", "thread", "attempt", "claim", resume=(leaf,),
                             on_checkpoint=unexpected_checkpoint),
        )
    assert len(checked) == 2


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
