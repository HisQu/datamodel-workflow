"""The content digest of a process item version (PS-10): stored, so its form is frozen."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.steps import StepContent
from dmw.kernel.digests import sha256_digest
from dmw.kernel.json_forms.stored_forms import legacy_sorted_indent_json_bytes

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent

_DIGEST_EXCLUDED: Final = frozenset({"name", "lifecycle"})


def content_digest(content: ProcessContent) -> str:
    """SHA-256 of the content without ID, name and lifecycle (PS-10); stored, so frozen."""
    model = content.definition if isinstance(content, StepContent) else content
    fields = model.model_dump(mode="json", by_alias=True, exclude=set(_DIGEST_EXCLUDED))
    return sha256_digest(legacy_sorted_indent_json_bytes({"kind": _kind_name(content), **fields}))


def _kind_name(content: ProcessContent) -> str:
    if isinstance(content, StepContent):
        return f"step/{content.definition.kind}"
    return content.item_kind.value
