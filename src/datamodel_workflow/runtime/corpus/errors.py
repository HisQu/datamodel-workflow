"""Translate Mongo driver faults at the existing corpus operation boundary."""

from collections.abc import Iterator
from contextlib import contextmanager

from pymongo.errors import PyMongoError

from ...corpus.models import CorpusUnavailable


@contextmanager
def corpus_storage_errors() -> Iterator[None]:
    try:
        yield
    except PyMongoError:
        raise CorpusUnavailable(
            "Source temporarily unavailable; retry the same operation."
        ) from None
