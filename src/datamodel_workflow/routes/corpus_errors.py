"""Shared source and import HTTP rejection mapping."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.corpus.models import SourceConflict, CorpusUnavailable
from datamodel_workflow.corpus.imports.readers import MongoReadError
from datamodel_workflow.http_errors import domain_errors
from datamodel_workflow.runtime.corpus.errors import corpus_storage_errors


@contextmanager
def source_errors() -> Iterator[None]:
    with domain_errors():
        try:
            with corpus_storage_errors():
                yield
        except SourceConflict as error:
            raise HTTPException(
                409,
                detail=jsonable_encoder(
                    {
                        "code": "source_conflict",
                        "message": "The source changed; refresh and retry.",
                        "current": error.current,
                        "candidate": error.candidate,
                    }
                ),
            ) from None
        except (CorpusUnavailable, TimeoutError):
            raise HTTPException(
                503,
                detail={
                    "code": "source_unavailable",
                    "message": "Source temporarily unavailable; retry the same operation.",
                },
            ) from None


@contextmanager
def import_errors() -> Iterator[None]:
    with source_errors():
        try:
            yield
        except MongoReadError as error:
            if error.kind in {"limit", "invalid_source"}:
                raise InvalidRequest(
                    "The installed source selection exceeds its limits or is invalid.",
                    code="corpus.import.source_invalid",
                ) from None
            raise HTTPException(
                503,
                detail={
                    "code": "import_source_unavailable",
                    "message": "The installed source is unavailable; retry the same operation.",
                },
            ) from None
