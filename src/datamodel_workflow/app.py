# ruff: noqa: E402
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from typing import Any
from pymongo.asynchronous.collection import AsyncCollection
import sys
import logging

from datamodel_workflow.runtime.settings.bootstrap import (
    ensure_stdlib_uuid_preload,
    install_global_log_redaction,
)

ensure_stdlib_uuid_preload()

from datamodel_workflow.runtime.settings.application import (
    capture_application_environment,
)
from datamodel_workflow.runtime.settings.bootstrap import load_application_runtime

install_global_log_redaction()
# Capture application settings before compatibility bootstrap mutates process values.
application_environment = capture_application_environment()
application_settings = load_application_runtime(environ=application_environment)

from fastapi import FastAPI, Request, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from .runtime import authentication as auth_runtime
from .http_transport import auth_routes
from datamodel_workflow.runtime import ontology_branches as branch_storage
from .runtime.github_auth import is_github_auth_configured
from .runtime.snapshots import (
    close_snapshot_source,
    get_snapshot_source,
)
from .i18n import tr as _tr
from .http_transport.request_logging import (
    sanitize_request_body_for_logging,
    should_omit_request_body_logging,
    sanitize_validation_errors,
)
from MongoDBAPI.database_connector import close_mongo_client, get_db
from .runtime.mongo_topology import require_transactions
from .routes.ner import create_ner_router
from .routes.ontology import create_ontology_router
from .runtime.ontology_source import (
    OntologyReadSource,
    legacy_ontology_publication_allowed,
)
from .routes.core_preview import create_core_preview_router
from .routes.github_annotation import create_github_annotation_router
from .routes.github_webhook import create_github_webhook_router
from .routes.datamodel_snapshots import create_snapshot_router
from .routes.threads import create_thread_router
from .routes.thread_publishing import PublicationTarget
from .routes.pipeline import create_pipeline_router
from .routes.recipe_editor import create_recipe_editor_router
from .routes.researchspace import create_researchspace_router
from .routes.cq_capture import create_cq_capture_router
from .routes.result_grants import create_result_grants_router
from .routes.model_review import create_model_review_router
from .routes.thread_contracts import thread_scope_dependency
from .routes.thread_batches import create_batch_router
from .routes.prompts import create_prompt_router
from .routes.validation import create_validation_router
from .runtime.pipeline import PipelineRuntime, build_pipeline_runtime
from .runtime.recipe_layouts import RecipeLayouts
from .runtime.cq_capture import CQManagerCapture, load_cq_manager_token
from .core.errors import ResourceNotFound
from .runtime.inputs import CurrentCorpusAccess
from .runtime.exports import export_service
from .runtime.export_journal import ExportRepository
from .export.service import ExportService
from .export.config import ExportConfig
from datamodel_workflow.runtime.settings.deployment import (
    get_jwt_settings,
    load_database_settings,
    load_http_settings,
    load_github_settings,
)
from .runtime.bounded_execution import configure_sandbox, close_sandbox
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.scopes import ThreadScope

current_corpus_access = CurrentCorpusAccess(application_settings)
from .routes.issues import create_issue_router
from .routes.regests import create_regests_router
from .routes.corpus import create_corpus_router
from .routes.connections import create_connections_router
from .routes.model_catalog import create_model_catalog_router
from .routes.project_settings import create_project_settings_router
from .routes.project_branches import create_project_branches_router
from .runtime.project_branches import (
    MongoProjectBranchRegistry,
    ProjectBranches,
    build_project_branches,
)
from .routes.documents import create_documents_router
from .routes.user_preferences import create_user_preferences_router
from .runtime.documents import Documents
from .runtime.user_preferences import build_user_preferences_service
from .projects.user_preferences import UserPreferencesService
from .http_transport.auth_dependencies import get_current_user
from .runtime.project_settings import (
    MongoProjectStore,
    build_project_service,
    load_current_project,
    require_project_permission,
)
from .projects.permissions import Permission
from .http_transport.project_access import project_permission_dependency
from .projects.config import ProjectConfig
from .projects.service import ProjectService
from .core.usage import ConnectionRoutingPolicy
from .corpus.imports.config import CorpusImportConfig
from .routes.runners import create_runners_router
from .routes.profile_portrait import create_profile_portrait_router
from datamodel_workflow.runtime.connections import (
    COLLECTION as CONNECTIONS_COLLECTION,
    ConnectionService,
)
from datamodel_workflow.runtime.connection_usage import ConnectionUsageService
from .runtime.credentials import (
    configured_provider_base_urls,
    installation_credentials,
)

installed_provider_credentials = installation_credentials()
from .runtime.runners import build_runner_service
from datamodel_workflow.runtime.runner_service import RunnerService
from .corpus.service import CorpusService
from .runtime.corpus.repository import CorpusRepository
from .runtime.corpus.imports.service import ImportService
from .runtime.corpus.sources import (
    installed_corpus_source,
)

database_settings = load_database_settings()
http_settings = load_http_settings()
github_settings = load_github_settings()
DB_NAME = database_settings.name
RAW_COLLECTION_NAME = database_settings.raw_collection
ANNOTATED_COLLECTION_NAME = database_settings.annotations_collection
ONTOLOGY_COLLECTION_NAME = database_settings.ontologies_collection

# Configure Logging (Adjust level as needed: INFO or DEBUG)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def _app_lifespan(_app: FastAPI) -> AsyncIterator[None]:
    get_jwt_settings()
    try:
        configure_sandbox(application_settings.sandbox)
        await require_transactions(await get_db(DB_NAME))
        await auth_runtime.ensure_auth_indexes()
        await MongoProjectStore(await get_db(DB_NAME)).ensure_indexes()
        if application_settings.workflow.publication_repository is None:
            await branch_storage.ensure_main_branch()
        else:
            await MongoProjectBranchRegistry(
                await get_db(DB_NAME),
                collection=database_settings.project_branches_collection,
            ).ensure_indexes()
        await ImportService(
            (await _corpus_service()).repository,
            limits=application_settings.project.corpus_imports.limits,
        ).ensure_indexes()
        await ConnectionService(
            (await get_db(DB_NAME))[CONNECTIONS_COLLECTION]
        ).ensure_indexes()
        await ConnectionUsageService(await get_db(DB_NAME)).ensure_indexes()
        await (await _pipeline_runtime()).store.ensure_indexes()
        await (await _runner_service()).ensure_indexes()
        await ExportRepository(await get_db(DB_NAME)).ensure_indexes()
        yield
    finally:
        close_sandbox()
        close_snapshot_source()
        await close_mongo_client()


app = FastAPI(lifespan=_app_lifespan)
ALLOWED_ORIGINS = http_settings.allowed_origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_routes.router, prefix="/auth", tags=["auth"])
app.include_router(create_profile_portrait_router(application_settings.portrait))
app.include_router(create_validation_router())


async def _connection_collection() -> AsyncCollection[dict[str, Any]]:
    collection: AsyncCollection[dict[str, Any]] = (await get_db(DB_NAME))[
        CONNECTIONS_COLLECTION
    ]
    return collection


app.include_router(create_connections_router(_connection_collection))


async def _personal_connections() -> ConnectionService:
    return ConnectionService(
        await _connection_collection(),
        provider_base_urls=configured_provider_base_urls(),
    )


async def _runner_service() -> RunnerService:
    return build_runner_service(
        await get_db(DB_NAME), policy=application_settings.runners
    )


async def _project_service() -> ProjectService:
    return build_project_service(application_settings, await get_db(DB_NAME))


async def _project_branches() -> ProjectBranches:
    return build_project_branches(application_settings, await get_db(DB_NAME))


async def _current_project() -> ProjectConfig:
    return await load_current_project(application_settings, await get_db(DB_NAME))


async def _current_routing_policy() -> ConnectionRoutingPolicy:
    return (await _current_project()).connection_policy


async def _current_import_config() -> CorpusImportConfig:
    return (await _current_project()).corpus_imports


async def _current_ontology_source() -> OntologyReadSource:
    return OntologyReadSource(
        application_settings.with_project(await _current_project())
    )


async def _authorize_project(owner_id: str, permission: Permission) -> None:
    await require_project_permission(
        application_settings, await get_db(DB_NAME), owner_id, permission
    )


app.include_router(
    create_project_settings_router(
        service_factory=_project_service, authenticated=get_current_user
    )
)

app.include_router(
    create_project_branches_router(
        service_factory=_project_branches, authenticated=get_current_user
    )
)


app.include_router(create_runners_router(service_factory=_runner_service))
app.include_router(
    create_model_catalog_router(
        connections=_personal_connections,
        runners=_runner_service,
        routing_policy=application_settings.project.connection_policy,
        routing_policy_reader=_current_routing_policy,
        installation_credentials=installed_provider_credentials,
    )
)


async def _corpus_service() -> CorpusService[CorpusRepository]:
    database = await get_db(DB_NAME)
    return installed_corpus_source(
        await load_current_project(application_settings, database), database
    )


app.include_router(
    create_corpus_router(
        service_factory=_corpus_service,
        policy=application_settings.project.corpus_policy,
        policy_reader=current_corpus_access.current_policy,
        imports=application_settings.project.corpus_imports,
        imports_reader=_current_import_config,
    )
)


async def _cq_capture_service() -> CQManagerCapture:
    return CQManagerCapture(
        await _corpus_service(),
        config=lambda: application_settings.current().cq_capture,
        policy=current_corpus_access.current_policy,
        token=load_cq_manager_token,
    )


app.include_router(
    create_cq_capture_router(
        project_id=application_settings.project.project_id,
        service_factory=_cq_capture_service,
    )
)
configured_modelling = application_settings.workflow.modelling
from .runtime.demo import demo_root, REPOSITORY as DEMO_REPOSITORY
from .runtime.demo_sources.personal import LocalGitPersonalPrompts
from .runtime.prompt_repository import read_personal_branch, write_personal_branch

_demo_source_root = demo_root()
_local_personal_prompts = (
    LocalGitPersonalPrompts(_demo_source_root, DEMO_REPOSITORY)
    if _demo_source_root is not None
    else None
)
app.include_router(
    create_prompt_router(
        default_source=application_settings.workflow.prompt_source,
        modelling_source=configured_modelling.prompt_source
        if configured_modelling
        else None,
        write_branch=application_settings.workflow.prompt_write_branch,
        corpus_search_policy=configured_modelling.corpus_search
        if configured_modelling
        else None,
        installed_sources=application_settings.workflow.recipe_sources,
        reader=_local_personal_prompts.read
        if _local_personal_prompts
        else read_personal_branch,
        writer=_local_personal_prompts.write
        if _local_personal_prompts
        else write_personal_branch,
    )
)


async def _check_export_sources(
    scope: ThreadScope, references: tuple[DocumentRef, ...]
) -> None:
    await current_corpus_access.require_frozen_sources(scope.owner_id, references)


async def _check_export_write(scope: ThreadScope) -> None:
    await _authorize_project(scope.owner_id, Permission.ONTOLOGY_PUBLISH)


def _current_export_config() -> ExportConfig:
    return application_settings.current().exports


async def _export_service() -> ExportService:
    return export_service(
        await get_db(DB_NAME),
        project_id=application_settings.project.project_id,
        config=_current_export_config,
        check_sources=_check_export_sources,
        authorize_write=_check_export_write,
    )


async def _pipeline_runtime() -> PipelineRuntime:
    return await build_pipeline_runtime(application_settings)


async def _documents() -> Documents:
    runtime = await _pipeline_runtime()
    access = CurrentCorpusAccess(application_settings, runtime.store.database)
    return Documents(await _corpus_service(), access, runtime.results)


async def _user_preferences() -> UserPreferencesService:
    runtime = await _pipeline_runtime()
    return build_user_preferences_service(
        application_settings,
        runtime.store.database,
        runtime.store.thread_revisions,
        runtime.results,
    )


app.include_router(
    create_documents_router(
        service_factory=_documents,
        scope=thread_scope_dependency(
            project_id=application_settings.project.project_id,
            corpus_policy=current_corpus_access.allows_read,
        ),
    )
)
app.include_router(
    create_user_preferences_router(
        project_id=application_settings.project.project_id,
        service_factory=_user_preferences,
        corpus_policy=current_corpus_access.allows_read,
    )
)


async def _recipe_layouts() -> RecipeLayouts:
    return RecipeLayouts(await get_db(DB_NAME))


async def _researchspace_exports(project_id: str) -> ExportService:
    if project_id != application_settings.project.project_id:
        raise ResourceNotFound("Project is not installed")
    return await _export_service()


async def _researchspace_project(project_id: str) -> ProjectConfig | None:
    if project_id != application_settings.project.project_id:
        return None
    return await _current_project()


app.include_router(
    create_researchspace_router(
        projects=_researchspace_project,
        exports=_researchspace_exports,
    )
)


async def _check_branch(branch: str) -> None:
    if application_settings.current().workflow.publication_repository is None:
        await branch_storage.resolve_branch_context(branch)
    else:
        await (await _project_branches()).check(
            application_settings.project.project_id, branch
        )


def _publication_target() -> PublicationTarget | None:
    repository = application_settings.workflow.publication_repository
    if repository is None:
        return None
    from .runtime.publication_operations import MongoPublicationOperations
    from .runtime.github_publisher import get_git_publisher

    return PublicationTarget(
        repository=repository,
        git=get_git_publisher(repository),
        operations_factory=lambda service: MongoPublicationOperations(
            service.store.database,
            registry_collection=database_settings.project_branches_collection,
        ),
    )


app.include_router(
    create_thread_router(
        project_id=application_settings.project.project_id,
        service_factory=_pipeline_runtime,
        check_branch=_check_branch,
        corpus_policy=current_corpus_access.allows_read,
        publication=_publication_target(),
        export_service_factory=_export_service,
    )
)
app.include_router(
    create_batch_router(
        project_id=application_settings.project.project_id,
        service_factory=_pipeline_runtime,
        check_branch=_check_branch,
        corpus_policy=current_corpus_access.allows_read,
    )
)
app.include_router(
    create_pipeline_router(
        service_factory=_pipeline_runtime,
        scope=thread_scope_dependency(
            project_id=application_settings.project.project_id,
            corpus_policy=current_corpus_access.allows_read,
        ),
    )
)
app.include_router(
    create_recipe_editor_router(
        service_factory=_pipeline_runtime,
        layout_factory=_recipe_layouts,
        scope=thread_scope_dependency(
            project_id=application_settings.project.project_id,
            corpus_policy=current_corpus_access.allows_read,
        ),
    )
)
app.include_router(
    create_result_grants_router(
        service_factory=_pipeline_runtime,
        scope=thread_scope_dependency(
            project_id=application_settings.project.project_id,
            corpus_policy=current_corpus_access.allows_read,
        ),
    )
)
app.include_router(
    create_model_review_router(
        service_factory=_pipeline_runtime,
        scope=thread_scope_dependency(
            project_id=application_settings.project.project_id,
            corpus_policy=current_corpus_access.allows_read,
        ),
    )
)
app.include_router(
    create_snapshot_router(
        catalog=application_settings.snapshot_catalog,
        project_id=application_settings.project.project_id,
        source_factory=get_snapshot_source,
    )
)


def _configured_snapshot_repositories() -> frozenset[str]:
    repositories = {f"HisQu/{application_settings.project.datamodel_source.repository}"}
    catalog = application_settings.snapshot_catalog
    if catalog is not None:
        for module in catalog.modules:
            sources = (module.tbox, *(artifact.source for artifact in module.artifacts))
            repositories.update(
                source.repository
                for source in sources
                if source.ref_type in {"branch", "tag"}
            )
    return frozenset(repositories)


app.include_router(
    create_github_webhook_router(
        secret=(
            github_settings.webhook_secret.get_secret_value()
            if github_settings.webhook_secret is not None
            else ""
        ),
        repositories=_configured_snapshot_repositories(),
        source_factory=get_snapshot_source,
    )
)


async def handle_request_validation_error(
    request: Request, exc: Exception
) -> JSONResponse:
    """
    Log FastAPI request validation failures with sanitized payload snippets.
    """
    if not isinstance(exc, RequestValidationError):
        raise exc
    if should_omit_request_body_logging(request.url.path):
        sanitized_body = "<omitted for sensitive route>"
    else:
        body_bytes = await request.body()
        sanitized_body = sanitize_request_body_for_logging(
            body_bytes,
            path=request.url.path,
            content_type=request.headers.get("content-type", ""),
        )
    logger.warning(
        "Request validation failed for %s %s: errors=%s body=%s",
        request.method,
        request.url.path,
        sanitize_validation_errors(list(exc.errors()), request.url.path),
        sanitized_body,
    )
    return JSONResponse(
        status_code=422,
        content={
            "detail": jsonable_encoder(
                sanitize_validation_errors(
                    list(exc.errors()),
                    request.url.path,
                )
            ),
            "message": _tr(request, "common.request_validation_failed"),
        },
    )


app.add_exception_handler(RequestValidationError, handle_request_validation_error)

app.include_router(
    create_ner_router(authorize=_authorize_project),
    tags=["ner"],
)
app.include_router(
    create_ontology_router(
        legacy_publication=legacy_ontology_publication_allowed(application_settings),
        source=_current_ontology_source,
        authorize=_authorize_project,
    ),
    tags=["ontology"],
)
app.include_router(
    create_core_preview_router(
        project_id=application_settings.project.project_id,
        catalog=application_settings.snapshot_catalog,
        knowledge=application_settings.workflow.knowledge,
        source_factory=get_snapshot_source,
    ),
    tags=["ontology"],
    dependencies=[
        Depends(
            project_permission_dependency(Permission.CORPUS_READ, _authorize_project)
        )
    ],
)
app.include_router(
    create_github_annotation_router(authorize=_authorize_project),
    tags=["github-annotation"],
)
app.include_router(
    create_issue_router(),
    tags=["issues"],
)
app.include_router(
    create_regests_router(
        db_name=DB_NAME,
        raw_collection_name=RAW_COLLECTION_NAME,
        annotated_collection_name=ANNOTATED_COLLECTION_NAME,
        ontology_collection_name=ONTOLOGY_COLLECTION_NAME,
        authorize=_authorize_project,
    ),
    tags=["regests"],
)


# NER and ontology endpoints moved to dedicated router modules.

if __name__ == "__main__":
    if not is_github_auth_configured():
        print(
            "Warning: GitHub App auth is not configured. GitHub API calls will not work.",
            file=sys.stderr,
        )

    uvicorn_workers = http_settings.uvicorn_workers

    if uvicorn_workers > 1:
        logger.warning(
            "UVICORN_WORKERS=%s configured. If backend child processes keep dying, "
            "set UVICORN_WORKERS=1 (common on memory-constrained hosts).",
            uvicorn_workers,
        )

    uvicorn.run(
        "datamodel_workflow.app:app",
        host="0.0.0.0",
        port=8000,
        workers=uvicorn_workers,
    )
