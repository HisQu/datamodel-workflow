"""Safe transport of explicit domain errors and isolated request parsers."""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from uuid import uuid4
from typing import NoReturn

from fastapi import HTTPException
from pydantic import ValidationError

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
    StateConflict,
)
from ..core.diagnostics import exception_diagnostic
from ..corpus.models import CorpusReadAccessDenied, SourceConflict, CorpusUnavailable
from ..corpus.imports.readers import MongoReadError
from ..export.errors import ExportWriteDenied
from ..runtime.io_failures import STORAGE_FAILURES
from ..threads.pipeline import PipelineConflict
from fastapi.encoders import jsonable_encoder

logger = logging.getLogger(__name__)


def reject_legacy_result_mutation() -> NoReturn:
    """Old document/version selectors cannot authorize recorded human actions."""
    raise HTTPException(
        409,
        detail={
            "code": "result.recorded_action_required",
            "message": (
                "Record edits, reviews and acceptance through "
                "/api/runs/{thread_id}/human-input with expected_revision and "
                "input (step_id, actor_id, reason, payload). The pending recipe step "
                "binds the exact result. Reuse a recorded result through "
                "/api/runs bound_inputs with its ArtifactRef; reuse does not accept "
                "it. Rejection preserves evidence; historical deletion is unavailable."
            ),
        },
    )


def server_failure(
    error: Exception, *, cause: Exception | None = None
) -> HTTPException:
    code = (
        IntegrityViolation.code
        if isinstance(error, IntegrityViolation)
        else "internal_error"
    )
    error_id = uuid4().hex
    logger.error(
        "Request failed: code=%s error_id=%s diagnostic=%s",
        code,
        error_id,
        exception_diagnostic(error, cause=cause),
    )
    return HTTPException(
        500,
        detail={
            "code": code,
            "message": "The request could not be completed.",
            "error_id": error_id,
        },
    )


def invalid_request(error: InvalidRequest) -> HTTPException:
    detail = {"code": error.code, "message": error.public_message}
    if error.issues:
        return HTTPException(422, detail={**detail, "errors": error.issues})
    return HTTPException(422, detail=detail)


def map_source_error(error: Exception) -> HTTPException | None:
    if isinstance(error, SourceConflict):
        return HTTPException(
            409,
            detail=jsonable_encoder(
                {
                    "code": "source_conflict",
                    "message": "The source changed; refresh and retry.",
                    "current": error.current,
                    "candidate": error.candidate,
                }
            ),
        )
    if isinstance(error, (CorpusUnavailable, *STORAGE_FAILURES)):
        return HTTPException(
            503,
            detail={
                "code": "source_unavailable",
                "message": "Source temporarily unavailable; retry the same operation.",
            },
        )
    return None


def map_import_error(error: Exception) -> HTTPException | None:
    if isinstance(error, MongoReadError):
        if error.kind in {"limit", "invalid_source"}:
            return invalid_request(
                InvalidRequest(
                    "The installed source selection exceeds its limits or is invalid.",
                    code="corpus.import.source_invalid",
                )
            )
        return HTTPException(
            503,
            detail={
                "code": "import_source_unavailable",
                "message": "The installed source is unavailable; retry the same operation.",
            },
        )
    return map_source_error(error)


def map_record_error(error: Exception) -> HTTPException | None:
    return (
        HTTPException(503, detail="Record storage is unavailable.")
        if isinstance(error, STORAGE_FAILURES)
        else None
    )


def map_pipeline_error(error: Exception) -> HTTPException | None:
    return (
        HTTPException(409, detail={"code": error.code, "message": error.public_message})
        if isinstance(error, PipelineConflict)
        else None
    )


def map_export_error(error: Exception) -> HTTPException | None:
    return (
        HTTPException(
            403,
            detail={
                "code": "export_write_denied",
                "message": "Export destination write access denied.",
            },
        )
        if isinstance(error, ExportWriteDenied)
        else None
    )


def map_domain_error(error: Exception) -> HTTPException | None:
    from ..projects.administration import ProjectAccessDenied, ProjectConflict

    if isinstance(error, (ProjectAccessDenied, ProjectConflict)):
        return HTTPException(
            403 if isinstance(error, ProjectAccessDenied) else 409,
            detail={"code": error.code, "message": str(error)},
        )
    if isinstance(error, StateConflict):
        return HTTPException(
            409, detail={"code": error.code, "message": error.public_message}
        )
    if isinstance(error, InvalidRequest):
        return invalid_request(error)
    if isinstance(error, ResourceNotFound):
        return HTTPException(
            404,
            detail={
                "code": ResourceNotFound.code,
                "message": "Requested resource was not found.",
            },
        )
    if isinstance(error, CorpusReadAccessDenied):
        return HTTPException(
            403,
            detail={
                "code": error.code,
                "message": "Corpus read access denied.",
            },
        )
    return None


@contextmanager
def domain_errors(
    translate: Callable[[Exception], HTTPException | None] | None = None,
) -> Iterator[None]:
    try:
        yield
    except HTTPException:
        raise
    except Exception as error:
        # Policy serialization uses the same sanitized HTTP failure boundary.
        with domain_errors():
            response = translate(error) if translate is not None else None
        raise response or map_domain_error(error) or server_failure(error) from None


@contextmanager
def request_data_errors(message: str, *, code: str) -> Iterator[None]:
    """Classify only parsing of caller-supplied data, never a whole use case."""
    try:
        yield
    except ValidationError as error:
        issues = tuple(
            {"loc": list(issue["loc"]), "type": issue["type"]}
            for issue in error.errors(
                include_url=False, include_context=False, include_input=False
            )
        )
        raise InvalidRequest(message, code=code, issues=issues) from None
    except (ValueError, TypeError):
        raise InvalidRequest(message, code=code) from None
