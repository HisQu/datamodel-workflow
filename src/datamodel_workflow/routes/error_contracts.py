"""Safe transport of explicit domain errors and isolated request parsers."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from ..diagnostics import exception_diagnostic
from ..corpus.models import CorpusReadAccessDenied

logger = logging.getLogger(__name__)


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


@contextmanager
def domain_errors() -> Iterator[None]:
    try:
        yield
    except InvalidRequest as error:
        raise invalid_request(error) from None
    except ResourceNotFound:
        raise HTTPException(
            404,
            detail={
                "code": ResourceNotFound.code,
                "message": "Requested resource was not found.",
            },
        ) from None
    except CorpusReadAccessDenied:
        raise HTTPException(
            403,
            detail={
                "code": "corpus_read_denied",
                "message": "Corpus read access denied.",
            },
        ) from None
    except HTTPException:
        raise
    except Exception as error:
        raise server_failure(error) from None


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
