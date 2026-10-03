"""Neutral, reversible corpus/document identities and exact source projections."""

import base64
import binascii
import json

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.text_references import DocumentRef
from .models import SourceRevision, valid_id


def document_key(corpus_id: str, document_id: str) -> str:
    identity = (valid_id(corpus_id, "corpus ID"), valid_id(document_id, "document ID"))
    encoded = json.dumps(identity, ensure_ascii=False, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(encoded).decode("ascii").rstrip("=")


def document_identity(key: str) -> tuple[str, str]:
    try:
        value = json.loads(
            base64.b64decode(key + "=" * (-len(key) % 4), altchars=b"-_", validate=True)
        )
        if not isinstance(value, list) or len(value) != 2:
            raise ValueError("Expected a corpus/document pair")
        corpus_id, document_id = value
        if document_key(corpus_id, document_id) != key:
            raise ValueError("Document key is not canonical")
        return corpus_id, document_id
    except (ValueError, TypeError, UnicodeError, binascii.Error) as error:
        raise InvalidRequest(
            "Select a valid corpus/document identity", code="corpus.document_key"
        ) from error


class DocumentSource(FrozenModel):
    document_key: str
    revision: SourceRevision
    current: DocumentRef
    original: DocumentRef
