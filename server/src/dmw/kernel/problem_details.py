"""RFC 9457 problem details: the one shape every surface returns a `DmwError` in (NFR-5,
architecture §7). The cause is never included."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, JsonValue

if TYPE_CHECKING:
    from dmw.kernel.errors import DmwError
    from dmw.kernel.ids import RequestId


class ProblemDetails(BaseModel):
    """RFC 9457 problem details, with DMW's extension members `code`, `request_id` and
    `details`."""

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    problem_type: str = Field(
        alias="type", description="URI of the problem type: urn:dmw:error:<code>."
    )
    title: str = Field(
        description="Short summary of the problem type; the same for every occurrence."
    )
    status: int = Field(description="HTTP status code.")
    detail: str = Field(description="Explanation of this occurrence.")
    instance: str = Field(description="The request path this occurrence belongs to.")
    code: str = Field(description="Stable machine-readable error code.")
    request_id: str = Field(description="ID of the request; it appears in every server log line.")
    details: dict[str, JsonValue] = Field(description="Structured facts about this occurrence.")


def problem_details_for(error: DmwError, *, request_id: RequestId, instance: str) -> ProblemDetails:
    """Serialise `error` as problem details. The cause is never included."""
    return ProblemDetails(
        problem_type=error.code.problem_type_uri,
        title=error.code.title,
        status=error.code.http_status.value,
        detail=error.message,
        instance=instance,
        code=error.code.identifier,
        request_id=str(request_id),
        details=dict(error.details),
    )
