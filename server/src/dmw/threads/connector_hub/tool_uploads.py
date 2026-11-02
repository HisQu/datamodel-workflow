"""How a tool turn's output of an uploaded value kind reaches the server: the connector uploads
it, up to the size the server takes, instead of sending it inline with the result."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.public.process import UPLOADED_VALUE_KINDS
from dmw.threads.protocol.tool_turns import ToolOutputUploadDeclaration

if TYPE_CHECKING:
    from dmw.content.public.process import ValueKind


@dataclass(frozen=True, slots=True)
class UploadLimits:
    """The bytes an upload may have: `whole` for a file the server reads at once, `streamed`
    for one it reads line by line (`ValueUpload.streamed`)."""

    whole: int
    streamed: int

    def of(self, kind: ValueKind) -> int | None:
        """The bound for an output of `kind`; `None` for a kind sent inline."""
        upload = UPLOADED_VALUE_KINDS.get(kind)
        if upload is None:
            return None
        return self.streamed if upload.streamed else self.whole


def upload_declaration(kind: ValueKind, limits: UploadLimits) -> ToolOutputUploadDeclaration | None:
    """The upload an output of `kind` makes; `None` for a kind sent inline."""
    upload = UPLOADED_VALUE_KINDS.get(kind)
    maximum = limits.of(kind)
    if upload is None or maximum is None:
        return None
    return ToolOutputUploadDeclaration(
        field=upload.field, media_type=upload.media_type, maximum_bytes=maximum
    )
