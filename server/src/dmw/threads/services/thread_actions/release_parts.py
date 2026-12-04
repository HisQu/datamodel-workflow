"""What a person's answer to a `release_part` step must hold (ADR-0026 slice 3b). The Thread's
conversation records the answer only after these checks.

The answer is the whole release request with the step's own part filled. A part after the
first keeps what the request so far holds, so the release step later reads one request whose
every part was chosen by the step that owns it. Its form is checked here alone; whether the
release may go where the `where` part sends it is module D's to say.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.public.process import (
    ReleasePart,
    ReleaseRequestValue,
    ValueKind,
    value_problems,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads.domain.turn_entries import ToolValueOutput

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ProjectId
    from dmw.threads.domain.entries import HumanStepRequestedPayload
    from dmw.threads.domain.turn_entries import StructuredOutput
    from dmw.threads.services.tool_turns.release_effects import KnowledgeReleases

RELEASE_PART_RESPONSE: Final = "release_part"

_CHOSEN_BEFORE: Final = {
    ReleasePart.WHAT: frozenset[str](),
    ReleasePart.METADATA: frozenset({"model_version", "members", "expected_latest_version"}),
    ReleasePart.WHERE: frozenset(
        {"model_version", "members", "expected_latest_version", "metadata"}
    ),
}
"""The fields an earlier part chose, which this part keeps as they are."""

_CHOSEN_LATER: Final = {
    ReleasePart.WHAT: ("metadata", "publish_to_researchspace"),
    ReleasePart.METADATA: ("publish_to_researchspace",),
    ReleasePart.WHERE: (),
}
"""The fields a later part chooses, still empty in this part's answer."""


def release_part_result(
    request: HumanStepRequestedPayload, result: StructuredOutput | None
) -> ToolValueOutput:
    """The answer's `release_request`, with its digest made here; `OUTPUT_INVALID` with the
    problems if it does not fill exactly this step's part."""
    part = ReleasePart(str(request.response.get("part")))
    problems: list[str] = []
    if (
        not isinstance(result, ToolValueOutput)
        or result.value_kind is not ValueKind.RELEASE_REQUEST
    ):
        problems.append("A release step is answered with the release request.")
        value: JsonValue = None
    else:
        value = result.value
        problems.extend(value_problems(ValueKind.RELEASE_REQUEST, value))
    if not problems:
        problems.extend(_part_problems(part, ReleaseRequestValue.model_validate(value), request))
    if problems:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            " ".join(problems),
            details={"problems": [*problems]},
        )
    return ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.RELEASE_REQUEST,
        value=value,
        digest=jcs_digest(value),
    )


async def require_destination(
    request: HumanStepRequestedPayload,
    answer: ToolValueOutput,
    project_id: ProjectId,
    releases: KnowledgeReleases | None,
) -> None:
    """A `where` answer that sends the release to ResearchSpace too, refused now if module D
    says the project's releases can't go there, so no release is made only for its
    publication to fail (O1 of the library proof, 2 Nov). `answer` passed
    `release_part_result`."""
    if ReleasePart(str(request.response.get("part"))) is not ReleasePart.WHERE:
        return
    if not ReleaseRequestValue.model_validate(answer.value).publish_to_researchspace:
        return
    if releases is None:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "Releases are not connected.")
    await releases.require_publishing(project_id)


def _part_problems(
    part: ReleasePart, answer: ReleaseRequestValue, request: HumanStepRequestedPayload
) -> list[str]:
    problems: list[str] = []
    if part is ReleasePart.METADATA and answer.metadata is None:
        problems.append("Give the release a title and a licence.")
    if part is ReleasePart.WHERE and answer.publish_to_researchspace is None:
        problems.append("Choose whether the release goes to ResearchSpace.")
    problems.extend(
        f"'{field}' is chosen by a later step."
        for field in _CHOSEN_LATER[part]
        if getattr(answer, field) is not None
    )
    kept = _CHOSEN_BEFORE[part]
    if not kept:
        return problems
    earlier = _request_so_far(request)
    if earlier is None:
        problems.append("The release so far is missing from the step's input.")
    elif answer.model_dump(include=set(kept)) != earlier.model_dump(include=set(kept)):
        problems.append("A release step changes only its own part.")
    return problems


def _request_so_far(request: HumanStepRequestedPayload) -> ReleaseRequestValue | None:
    read = request.reviewed_input()
    value = read.value if read is not None else None
    if not isinstance(value, ToolValueOutput) or value.value_kind is not ValueKind.RELEASE_REQUEST:
        return None
    try:
        return ReleaseRequestValue.model_validate(value.value)
    except ValidationError:
        return None
