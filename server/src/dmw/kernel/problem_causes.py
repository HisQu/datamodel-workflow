"""What a registry code means beyond its status and title: whether trying again helps, and the
typed cause its details carry (M1, "every failure carries its cause"; NFR-5).

A code declares its cause type only when a reader needs the facts typed. Other codes keep free
`details`: the same key means different things under different codes (`limit` is a number for
size limits, a window under `agent_failed`), so one shared cause type would mistype them.

`error_schema.py` exports both facts to the connector and the web app, so neither decides them
again.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Annotated, Final

from pydantic import AwareDatetime, BaseModel, ConfigDict, StringConstraints

if TYPE_CHECKING:
    from http import HTTPStatus

AGENT_MESSAGE_MAXIMUM: Final = 1000
"""The most characters of an agent's own failure words a Run keeps (D-4: shown "redacted and
bounded", beside DMW's classified cause). Long enough for a provider's error sentence with its
reset time; short enough that a pasted prompt or stack trace cannot fill a Run. Built
provisionally, awaiting acceptance (orchestrator e0d1188f, 2 Dec)."""


class ProblemCause(BaseModel):
    """Base of a code's typed details. Fields a newer peer adds are ignored, so an older server
    still accepts its problems (connector-protocol.md, versioning)."""

    model_config = ConfigDict(frozen=True, extra="ignore", use_attribute_docstrings=True)


@unique
class AgentFailureReason(StrEnum):
    """Why an agent's turn or session failed, as the connector classifies it (F-2)."""

    NOT_LOGGED_IN = "not_logged_in"
    USAGE_LIMIT = "usage_limit"
    MODEL_UNAVAILABLE = "model_unavailable"
    CONTEXT_TOO_LONG = "context_too_long"
    NETWORK = "network"
    NOT_STARTED = "not_started"
    TIMED_OUT = "timed_out"
    EXITED = "exited"
    ERROR = "error"


@unique
class UsageLimit(StrEnum):
    """The limit of the LLM account behind an agent: Claude Code's 5-hour or weekly limit, a
    provider's request rate limit, or a usage or credit limit that names no window."""

    FIVE_HOUR = "five_hour"
    WEEKLY = "weekly"
    RATE = "rate"
    USAGE = "usage"


@unique
class SessionOpenStage(StrEnum):
    """Where opening a turn's agent session stopped (CN-5 step 4)."""

    PROGRAM_START = "program_start"
    INITIALIZE = "initialize"
    SESSION_NEW = "session_new"
    SESSION_CONFIG = "session_config"


@unique
class ProgramChoice(StrEnum):
    """Whether the agent program that ran is the one DMW bundles or the PC owner's own."""

    BUNDLED = "bundled"
    OWN = "own"


AgentMessage = Annotated[str, StringConstraints(min_length=1, max_length=AGENT_MESSAGE_MAXIMUM)]


class AgentFailedCause(ProblemCause):
    """The details of `agent_failed`. Every field is optional: a connector names only what it
    found, and a failure to prepare the session names nothing."""

    reason: AgentFailureReason | None = None
    agent_id: str | None = None
    """The agent on the PC, so the Run can offer its fix there."""
    agent_error_code: float | None = None
    """The agent's JSON-RPC error code, as the connector forwards it: any JSON number, since
    released connectors pass on whatever number an agent sends (`1e+21` included)."""
    limit: UsageLimit | None = None
    """For `usage_limit`: which limit was reached."""
    resets_at: AwareDatetime | None = None
    """For `usage_limit`: when it resets; `null` where the agent names no instant."""
    system_error: str | None = None
    """The operating system's error code when the program did not start, such as `ENOENT`."""
    stage: SessionOpenStage | None = None
    """Set when the session did not open."""
    program_choice: ProgramChoice | None = None
    program_version: str | None = None
    tested_version: str | None = None
    """The bundled program's version; `null` where DMW bundles none for this system."""
    agent_message: AgentMessage | None = None
    """The agent's own words, redacted and bounded by the server (D-4)."""


class RepositoryReferenceUnreadableCause(ProblemCause):
    """The details of `repository_reference_unreadable`: the part of a person's line that
    names no repository, branch, tag or commit DMW reads, so the page can quote it."""

    unread: str


@unique
class ImportFileKind(StrEnum):
    """What a local import uploads (content.md D-18): document files a converter cuts into
    documents, or one file of document records (D-7) that is imported as it is."""

    DOCUMENTS = "documents"
    DOCUMENT_RECORDS = "document_records"


class ImportKindMismatchCause(ProblemCause):
    """The details of `import_kind_mismatch`: a corpus's uploads run one import Workflow, which
    takes one kind of file; this upload is of the other kind."""

    upload_kind: ImportFileKind
    workflow_kind: ImportFileKind
    """The kind the corpus's import Workflow takes."""


@dataclass(frozen=True, slots=True)
class ErrorCodeSpecification:
    """What a code means on every surface: its stable identifier, HTTP status and title,
    whether trying the same again can help, and the type of its details if they are typed."""

    identifier: str
    http_status: HTTPStatus
    title: str
    retry_helps: bool = False
    """The cause is temporary or on the server's side, so the same request may succeed."""
    cause: type[ProblemCause] | None = None


def retryable(identifier: str, http_status: HTTPStatus, title: str) -> ErrorCodeSpecification:
    """A code whose cause is temporary or on the server's side: the same request may succeed,
    so a client offers "Try again"."""
    return ErrorCodeSpecification(identifier, http_status, title, retry_helps=True)
