"""An agent step's draft file on the host's PC, feature `run_boxes/1` (threads.md T-3b).

A step whose output is instance data has the agent write it into one file on the PC, check
it and submit it. `turn.start` names the draft (`StepDraft`); the connector keeps the file
per Run and step key, outside every workspace, and names its path to the agent. When the
agent checks or submits, the server asks the connector for the file (`draft.read`) and the
connector answers with its text, digest and size. Paths never leave the PC.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Final, Literal

from pydantic import Field

from dmw.threads.protocol.values import ProtocolModel, Sha256Digest, UuidV7

RUN_BOXES_FEATURE: Final = "run_boxes/1"
_FRAME_ENVELOPE_BYTES: Final = 65536
"""Room in an answer frame for everything but a draft's text."""


def draft_read_limit(maximum_frame_bytes: int) -> int:
    """The largest draft the server reads in one `draft.read`: its text must fit an answer
    frame even with every character escaped, so it gets under half the frame limit. A talk's
    starting draft is held to it too, or neither draft tool could read it."""
    return (maximum_frame_bytes - _FRAME_ENVELOPE_BYTES) // 2


class StepDraftOutput(StrEnum):
    """The output kinds a step writes as a draft file."""

    INSTANCE_DATA = "instance_data"


class StepDraft(ProtocolModel):
    """The draft of the turn's step, in `turn.start`."""

    output: StepDraftOutput
    continues: bool
    """True: an earlier turn of this step ended without its output, so the connector keeps
    the file and tells the agent to check it first and go on. False: the connector empties
    it before the turn."""
    text: str | None = Field(default=None, exclude_if=lambda value: value is None)
    """A talk's starting draft (F105): the result it is about, as draft lines. A connector
    that knows the field writes it over the file before the turn; one that does not keeps
    the file, as `continues` says."""


class DraftRead(ProtocolModel):
    """`draft.read`: the server asks for the draft of one running turn."""

    turn_id: UuidV7
    maximum_bytes: Annotated[int, Field(ge=1)]
    """A larger file is refused (`too_large`): its text must fit the answer's frame."""


class DraftText(ProtocolModel):
    kind: Literal["read"]
    text: str
    """The file's bytes as UTF-8."""
    sha256: Sha256Digest
    size_bytes: Annotated[int, Field(ge=0)]


class DraftUnavailableReason(StrEnum):
    NO_TURN = "no_turn"
    """The connector runs no turn with a draft under this ID."""
    NO_FILE = "no_file"
    """The draft file is missing, or is not a regular file inside the draft folder."""
    TOO_LARGE = "too_large"
    NOT_TEXT = "not_text"
    """The bytes are not UTF-8."""


class DraftUnavailable(ProtocolModel):
    kind: Literal["unavailable"]
    reason: DraftUnavailableReason


class DraftReadAnswer(ProtocolModel):
    """`draft.read.answer`, `in_reply_to` the request."""

    outcome: Annotated[DraftText | DraftUnavailable, Field(discriminator="kind")]
