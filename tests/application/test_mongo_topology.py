"""API and worker reject unsupported Mongo deployments before storage mutations."""

from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest
from pymongo.errors import ConnectionFailure

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.settings.deployment import get_jwt_settings
from datamodel_workflow.corpus.models import CorpusUnavailable
from datamodel_workflow.runtime.corpus.visibility import CorpusVisibility
from datamodel_workflow.runtime.mongo_topology import (
    MongoDeploymentError,
    require_transactions,
)


UNSUPPORTED = (
    {"maxWireVersion": 25},
    {"setName": "rs0", "maxWireVersion": 12},
)


def database(hello):
    result = MagicMock()
    result.command = AsyncMock(return_value=hello)
    return result


@pytest.mark.asyncio
@pytest.mark.parametrize("hello", UNSUPPORTED)
async def test_shared_requirement_rejects_standalone_and_pre_mongo5(hello):
    configured = database(hello)
    with pytest.raises(MongoDeploymentError) as failure:
        await require_transactions(configured)
    assert str(failure.value) == "DMW requires a MongoDB 5+ replica set"
    configured.command.assert_awaited_once_with("hello")


@pytest.mark.asyncio
@pytest.mark.parametrize("wire_version", [13, 25])
async def test_shared_requirement_accepts_mongo5_and_newer_replica_sets(wire_version):
    configured = database({"setName": "rs0", "maxWireVersion": wire_version})
    await require_transactions(configured)
    configured.command.assert_awaited_once_with("hello")


@pytest.mark.asyncio
async def test_connection_failure_has_only_sanitized_deployment_message():
    configured = database({})
    configured.command.side_effect = ConnectionFailure(
        "mongodb://private-user:secret@private-host"
    )
    with pytest.raises(MongoDeploymentError) as failure:
        await require_transactions(configured)
    assert str(failure.value) == (
        "Cannot verify MongoDB deployment; configure a reachable MongoDB 5+ replica set"
    )
    assert failure.value.__suppress_context__


@pytest.mark.asyncio
async def test_unexpected_command_failure_is_not_reclassified():
    configured = database({})
    unexpected = RuntimeError("implementation failure")
    configured.command.side_effect = unexpected
    with pytest.raises(RuntimeError) as failure:
        await require_transactions(configured)
    assert failure.value is unexpected


@pytest.mark.asyncio
@pytest.mark.parametrize("hello", UNSUPPORTED)
async def test_corpus_preserves_unavailable_before_transaction(hello):
    configured = database(hello)
    mutation = AsyncMock()
    with pytest.raises(CorpusUnavailable) as failure:
        await CorpusVisibility(configured).transaction(mutation)
    assert str(failure.value) == "corpus publication requires a MongoDB 5+ replica set"
    configured.client.start_session.assert_not_called()
    mutation.assert_not_awaited()


@pytest.mark.asyncio
async def test_corpus_accepts_supported_replica_topology():
    configured = database({"setName": "rs0", "maxWireVersion": 13})
    await CorpusVisibility(configured).require_transactions()
    configured.command.assert_awaited_once_with("hello")


@pytest.mark.asyncio
@pytest.mark.parametrize("hello", UNSUPPORTED)
async def test_api_startup_rejects_topology_before_indexes_or_branch_write(
    monkeypatch, hello
):
    from datamodel_workflow import app as application

    get_jwt_settings.cache_clear()
    monkeypatch.setenv("JWT_SECRET", "startup-fixture-only-signing-secret-32")
    configured = database(hello)
    indexes = AsyncMock()
    main_branch = AsyncMock()
    monkeypatch.setattr(application, "get_db", AsyncMock(return_value=configured))
    monkeypatch.setattr(application.auth_runtime, "ensure_auth_indexes", indexes)
    monkeypatch.setattr(application.branch_storage, "ensure_main_branch", main_branch)
    close = AsyncMock()
    monkeypatch.setattr(application, "close_mongo_client", close)
    monkeypatch.setattr(application, "close_snapshot_source", Mock())
    monkeypatch.setattr(application, "configure_sandbox", Mock())
    monkeypatch.setattr(application, "close_sandbox", Mock())
    try:
        with pytest.raises(MongoDeploymentError) as failure:
            async with application.app.router.lifespan_context(application.app):
                pytest.fail("unsupported deployment started API")
        assert str(failure.value) == "DMW requires a MongoDB 5+ replica set"
        indexes.assert_not_awaited()
        main_branch.assert_not_awaited()
        close.assert_awaited_once()
        application.configure_sandbox.assert_called_once_with(
            application.application_settings.sandbox
        )
        application.close_sandbox.assert_called_once()
    finally:
        get_jwt_settings.cache_clear()


def worker_dependencies(monkeypatch, hello):
    from MongoDBAPI import database_connector
    from datamodel_workflow.runtime.settings import bootstrap as env
    from datamodel_workflow.runtime import bounded_execution
    from datamodel_workflow.runtime import pipeline, snapshots
    from datamodel_workflow.runtime import worker_lock

    from datamodel_workflow.runtime.settings.sandbox import SandboxPolicy

    settings = ApplicationSettings(
        sandbox=SandboxPolicy(workers=3, max_tasks_per_worker=7)
    )
    configure_pool = Mock()
    monkeypatch.setattr(bounded_execution, "configure_sandbox", configure_pool)
    monkeypatch.setattr(bounded_execution, "close_sandbox", Mock())
    monkeypatch.setenv("MONGO_DB", "alternate_worker_database")
    monkeypatch.setenv("DMW_WORKFLOW__WORKER__CONCURRENCY", "1")

    def load_runtime(*, environ):
        assert "MONGO_DB" not in environ
        assert environ["DMW_WORKFLOW__WORKER__CONCURRENCY"] == "1"
        return settings

    monkeypatch.setattr(env, "load_application_runtime", load_runtime)
    configured = database(hello)

    async def get_database(_name):
        configure_pool.assert_called_once_with(settings.sandbox)
        return configured

    monkeypatch.setattr(
        database_connector, "get_db", AsyncMock(side_effect=get_database)
    )
    close = AsyncMock()
    monkeypatch.setattr(database_connector, "close_mongo_client", close)
    monkeypatch.setattr(snapshots, "close_snapshot_source", Mock())
    monkeypatch.setattr(worker_lock, "singleton_lock", lambda _path: nullcontext())
    service = AsyncMock()
    monkeypatch.setattr(pipeline, "build_pipeline_runtime", service)
    return configured, service, close


@pytest.mark.asyncio
@pytest.mark.parametrize("hello", UNSUPPORTED)
async def test_worker_startup_rejects_before_storage_setup_recovery_or_claim(
    monkeypatch, tmp_path, hello
):
    from datamodel_workflow.worker import run_worker
    from datamodel_workflow.runtime import bounded_execution

    configured, service, close = worker_dependencies(monkeypatch, hello)
    with pytest.raises(MongoDeploymentError) as failure:
        await run_worker(lock_file=tmp_path / "worker.lock", until_idle=True)
    assert str(failure.value) == "DMW requires a MongoDB 5+ replica set"
    configured.command.assert_awaited_once_with("hello")
    service.assert_not_awaited()
    close.assert_awaited_once()
    bounded_execution.close_sandbox.assert_called_once()


@pytest.mark.asyncio
async def test_worker_checks_configured_database_then_initializes_and_runs(
    monkeypatch, tmp_path
):
    from MongoDBAPI import database_connector
    from datamodel_workflow.worker import run_worker
    from datamodel_workflow.runtime import bounded_execution
    from datamodel_workflow.runtime import pipeline, runners
    from datamodel_workflow.threads import work_scheduler
    from datamodel_workflow.threads import pipeline as threads_pipeline
    from datamodel_workflow.runtime import connection_usage as usage
    from datamodel_workflow.runtime.corpus import sources

    configured, service_factory, close = worker_dependencies(
        monkeypatch,
        {"setName": "rs0", "maxWireVersion": 13},
    )
    recovery = AsyncMock()
    service = SimpleNamespace(
        store=SimpleNamespace(database=configured, recover_interrupted=recovery),
        registry=object(),
    )

    async def checked_service(_settings, *, database):
        assert database is configured
        configured.command.assert_awaited_once_with("hello")
        return service

    service_factory.side_effect = checked_service
    indexes = AsyncMock()
    indexed = SimpleNamespace(ensure_indexes=indexes)
    monkeypatch.setattr(
        sources,
        "installed_corpus_source",
        Mock(
            return_value=SimpleNamespace(repository=indexed),
        ),
    )
    monkeypatch.setattr(usage, "ConnectionUsageService", Mock(return_value=indexed))
    monkeypatch.setattr(
        runners,
        "build_runner_service",
        Mock(
            return_value=SimpleNamespace(ensure_indexes=indexes, dispatch=object()),
        ),
    )
    monkeypatch.setattr(pipeline, "PipelineExecutor", Mock())
    claim = object()
    monkeypatch.setattr(
        threads_pipeline,
        "PipelineWorker",
        Mock(return_value=SimpleNamespace(claim_work=claim)),
    )
    schedule = AsyncMock()
    scheduler = Mock(return_value=SimpleNamespace(run=schedule))
    monkeypatch.setattr(work_scheduler, "WorkScheduler", scheduler)

    await run_worker(lock_file=tmp_path / "worker.lock", until_idle=True)

    configured.command.assert_awaited_once_with("hello")
    database_connector.get_db.assert_awaited_once_with("alternate_worker_database")
    service_factory.assert_awaited_once()
    assert service_factory.await_args.kwargs["database"] is configured
    assert indexes.await_count == 3
    recovery.assert_awaited_once()
    (sources,) = scheduler.call_args.args
    assert [(item.name, item.claim) for item in sources] == [("threads", claim)]
    assert schedule.await_args.kwargs["until_idle"] is True
    close.assert_awaited_once()
    bounded_execution.close_sandbox.assert_called_once()
