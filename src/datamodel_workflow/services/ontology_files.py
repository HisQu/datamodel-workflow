"""Scoped source reads and the one retained ontology-file response builder."""

from __future__ import annotations

import logging
from typing import Any, Protocol
from dataclasses import dataclass

from requests import RequestException, HTTPError

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from ..ontology_file_manifest import OntologyFileManifestEntry, ontology_file_manifest
from ..github_errors import MovedReleaseTagError, GitHubFileNotFoundError
from ..ontology_refs import build_ontology_ref, ttl_sha256
from datamodel_workflow.core.content_hash import utf8_sha256
from ..application_settings import ApplicationSettings
from ..projects.config import DatamodelSourceConfig
from datamodel_workflow.core.context import DatamodelSelector, RefType, RunContext

logger = logging.getLogger(__name__)


class SourceFileReader(Protocol):
    def __call__(
        self, repo_name: str, file_path: str, *, ref_type: RefType, ref_name: str
    ) -> tuple[str, str | None, str | None]: ...


class ProjectAccessError(PermissionError):
    """The selected legacy capability cannot serve this operation's scope."""


def configuration_sha256(settings: ApplicationSettings) -> str:
    """Identify the resolved nonsecret configuration used by this operation."""
    return utf8_sha256(settings.model_dump_json())


def read_ontology_files(
    *, settings: ApplicationSettings, context: RunContext, fetch_file: SourceFileReader
) -> dict[str, Any]:
    """Read RG sources after checking scope, independently of the HTTP adapter."""
    require_ontology_read_access(settings=settings, context=context)
    if not isinstance(context.datamodel, DatamodelSelector):
        raise InvalidRequest(
            "A source read requires a datamodel selector.",
            code="ontology.source.selector_required",
        )
    return build_ontology_files_response(
        source=settings.project.datamodel_source,
        selector=context.datamodel,
        fetch_file=fetch_file,
    )


def require_ontology_read_access(
    *, settings: ApplicationSettings, context: RunContext
) -> None:
    """Apply the shared RG reader scope before any repository access."""
    if (
        settings.project.project_id != "rg"
        or context.project_id != settings.project.project_id
    ):
        raise ProjectAccessError(
            "The legacy ontology source adapter only serves project 'rg'."
        )
    if not context.actor.user_id or context.actor.permission_level < 0:
        raise ProjectAccessError(
            "An authenticated actor is required for ontology reads."
        )
    if context.operation != "ontology:read":
        raise ProjectAccessError("This service only permits ontology:read.")
    if context.configuration_sha256 != configuration_sha256(settings):
        raise ProjectAccessError(
            "The operation references a different project configuration."
        )


def build_ontology_files_response(
    *,
    source: DatamodelSourceConfig,
    selector: DatamodelSelector,
    fetch_file: SourceFileReader,
) -> dict[str, Any]:
    """Preserve the per-file legacy payload; these commits are not a closure identity.

    Legacy viewer/tag adapters also use this builder. Authentication and operation
    scope belong at their service boundaries, not in this formatting routine.
    """
    files: dict[str, dict[str, Any] | None] = {}
    pinned_commit: str | None = None
    for file_key, file_path in (
        ("ttl_raw", source.raw_path),
        ("ttl_processed", source.processed_path),
    ):
        try:
            content, commit_sha, blob_sha = fetch_file(
                source.repository,
                file_path,
                ref_type="commit" if pinned_commit else selector.ref_type,
                ref_name=pinned_commit or selector.ref_name,
            )
        except MovedReleaseTagError:
            raise
        except RequestException as exc:
            logger.warning("Could not fetch %s: %s", file_path, exc)
            files[file_key] = None
            continue
        if pinned_commit is not None and commit_sha != pinned_commit:
            raise IntegrityViolation(
                "Ontology source files resolved to different commits."
            )
        pinned_commit = commit_sha
        files[file_key] = {
            "content": content,
            "path": file_path,
            "commit_sha": commit_sha,
            "blob_sha": blob_sha,
            "ttl_sha256": ttl_sha256(content),
        }

    processed = files.get("ttl_processed") or {}
    ontology_ref = None
    if processed.get("content"):
        ontology_ref = build_ontology_ref(
            ref_type=selector.ref_type,
            ref_name=selector.ref_name,
            base_ref_name=selector.base_ref_name,
            commit_sha=processed.get("commit_sha"),
            ttl_content=processed["content"],
            file_path=processed["path"],
            repo_name=source.repository,
        ).model_dump()
    return {
        "success": True,
        "ref_type": selector.ref_type,
        "ref_name": selector.ref_name,
        "base_ref_name": selector.base_ref_name,
        "files": files,
        "ontology_ref": ontology_ref,
    }


@dataclass(frozen=True, slots=True)
class OntologyModuleFiles:
    entry: OntologyFileManifestEntry
    processed_ttl: str
    raw_ttl: str | None
    commit_sha: str
    blob_sha: str | None


def read_manifest_modules(
    *,
    repository: str,
    selector: DatamodelSelector,
    fetch_file: SourceFileReader,
    include_raw: bool = False,
) -> tuple[OntologyModuleFiles, ...]:
    """Read the retained RG manifest once at one immutable repository commit."""
    pinned_commit = selector.ref_name if selector.ref_type == "commit" else None
    modules: list[OntologyModuleFiles] = []
    for entry in ontology_file_manifest():
        try:
            processed, commit, blob = fetch_file(
                repository,
                entry.processed_path,
                ref_type="commit" if pinned_commit else selector.ref_type,
                ref_name=pinned_commit or selector.ref_name,
            )
            if not commit or (pinned_commit and commit != pinned_commit):
                raise IntegrityViolation("Ontology modules must resolve to one commit.")
            pinned_commit = commit
            raw = None
            if include_raw:
                raw, raw_commit, _ = fetch_file(
                    repository,
                    entry.raw_path,
                    ref_type="commit",
                    ref_name=commit,
                )
                if raw_commit != commit:
                    raise IntegrityViolation(
                        "Ontology modules must resolve to one commit."
                    )
        except MovedReleaseTagError:
            raise
        except GitHubFileNotFoundError:
            raise ResourceNotFound(
                f"Ontology file {entry.filename} is unavailable."
            ) from None
        except HTTPError as error:
            if error.response is not None and error.response.status_code == 404:
                raise ResourceNotFound(
                    f"Ontology file {entry.filename} is unavailable."
                ) from None
            raise
        if not processed.strip():
            raise ResourceNotFound(
                f"Processed ontology file {entry.filename} is empty."
            )
        modules.append(OntologyModuleFiles(entry, processed, raw, commit, blob))
    return tuple(modules)
