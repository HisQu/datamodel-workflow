"""How a tool turn's output of an uploaded value kind reaches the server: the connector uploads
it, up to the size the server takes, instead of sending it inline with the result."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import UPLOADED_VALUE_KINDS
from dmw.threads.protocol.tool_turns import ToolOutputUploadDeclaration

if TYPE_CHECKING:
    from dmw.content.public.process import ValueKind
    from dmw.threads.services.tool_turns.tool_uploads import UploadLimits


def upload_declaration(kind: ValueKind, limits: UploadLimits) -> ToolOutputUploadDeclaration | None:
    """The upload an output of `kind` makes; `None` for a kind sent inline."""
    upload = UPLOADED_VALUE_KINDS.get(kind)
    maximum = limits.of(kind)
    if upload is None or maximum is None:
        return None
    return ToolOutputUploadDeclaration(
        field=upload.field, media_type=upload.media_type, maximum_bytes=maximum
    )
