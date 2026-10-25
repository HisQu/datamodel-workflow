"""The content digest of a process item version (PS-10)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.steps import StepContent
from dmw.kernel.json_forms import jcs_digest

if TYPE_CHECKING:
    from dmw.content.process.definition_files import ProcessContent

_DIGEST_EXCLUDED: Final = frozenset({"name", "lifecycle"})


def content_digest(content: ProcessContent) -> str:
    """The digest of the content without ID, name and lifecycle (PS-10, `sha256-jcs:`)."""
    model = content.definition if isinstance(content, StepContent) else content
    fields = model.model_dump(mode="json", by_alias=True, exclude=set(_DIGEST_EXCLUDED))
    return jcs_digest({"kind": _kind_name(content), **fields})


def _kind_name(content: ProcessContent) -> str:
    if isinstance(content, StepContent):
        return f"step/{content.definition.kind}"
    return content.item_kind.value
