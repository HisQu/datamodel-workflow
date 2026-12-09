"""What a person's answer must hold for each kind of human step response (threads.md W-11).
Pure checks: the Thread's conversation records an answer only after them."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import CommentRule, ValueKind, value_problems
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.json_forms.rfc8785 import jcs_digest
from dmw.threads.domain.answering import REVIEW_CHANGE_SET_RESPONSE
from dmw.threads.domain.turn_entries import ToolValueOutput

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.threads.domain.entries import HumanStepRequestedPayload
    from dmw.threads.domain.turn_entries import StructuredOutput

WORKSPACE_FILE_RESPONSE: Final = "workspace_file"


def workspace_file_result(
    request: HumanStepRequestedPayload,
    path: str | None,
    result: StructuredOutput | None,
    metadata: Mapping[str, str] | None = None,
) -> ToolValueOutput:
    """The `workspace_file` value of an answer: the path, checked against the step's
    suffixes, with the facts the person gives about the file; the file itself is read on
    the host's PC by the tool step that uses it."""
    suffixes = request.response.get("suffixes")
    allowed = (
        tuple(suffix for suffix in suffixes if isinstance(suffix, str))
        if isinstance(suffixes, list)
        else ()
    )
    value: dict[str, JsonValue] = {"path": path}
    if metadata:
        value["metadata"] = dict(metadata)
    problems: list[JsonValue] = []
    if result is not None:
        problems.append("A workspace file is named by its path, not by a result.")
    if path is None:
        problems.append("Name the file by its path in your workspace.")
    else:
        problems.extend(value_problems(ValueKind.WORKSPACE_FILE, value))
        if allowed and not path.lower().endswith(allowed):
            problems.append(f"The file must end with {' or '.join(allowed)}.")
    if problems:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            " ".join(str(problem) for problem in problems),
            details={"problems": problems},
        )
    return ToolValueOutput(
        output_kind="value",
        value_kind=ValueKind.WORKSPACE_FILE,
        value=value,
        digest=jcs_digest(value),
    )


def workspace_file_answer(
    request: HumanStepRequestedPayload,
    path: str | None,
    metadata: Mapping[str, str] | None,
    result: StructuredOutput | None,
) -> StructuredOutput | None:
    """The answer's result once a named file is checked: a `workspace_file` step's value, or
    `result` as given; a file named to any other step is refused."""
    if request.response.get("kind") == WORKSPACE_FILE_RESPONSE:
        return workspace_file_result(request, path, result, metadata)
    if path is not None or metadata is not None:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "Only a step that asks for a workspace file takes one.",
            details={"field": "workspace_file"},
        )
    return result


def check_response(
    request: HumanStepRequestedPayload,
    *,
    comment: str | None,
    choice: str | None,
    result: StructuredOutput | None,
) -> None:
    """The answer fits the step's response definition (W-11)."""
    response = request.response
    kind = response.get("kind")
    problems: list[str] = []
    if kind == "text" and not (comment and comment.strip()):
        problems.append("A text response needs a comment.")
    if kind == "choice":
        options = response.get("options")
        keys = (
            {option.get("key") for option in options if isinstance(option, dict)}
            if isinstance(options, list)
            else set()
        )
        if choice not in keys:
            problems.append("The choice is none of the step's options.")
    if kind == REVIEW_CHANGE_SET_RESPONSE:
        problems.append("A change set review is answered with the curator's decision.")
    if kind in {"keep_memory", "review_memory"} and result is not None:
        problems.append("A memory step's result is the memory the server keeps or reviews.")
    if kind == "decide_results" and result is not None:
        problems.append("An acceptance step is answered with accept or reject, not a result.")
    if kind == "review_output":
        problems.extend(_review_output_problems(request, result))
    if (missing := comment_rule_problem(request, comment)) is not None:
        problems.append(missing)
    if problems:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            " ".join(problems),
            details={"problems": list(problems)},
        )


def comment_rule_problem(request: HumanStepRequestedPayload, comment: str | None) -> str | None:
    """Why the answer lacks the comment its review asks for, by the common review part's
    comment rule, whatever the review's kind (proposal 0.8, O1); `None` when it doesn't."""
    if request.response.get("comment") == CommentRule.REQUIRED and not (comment or "").strip():
        return "This review needs a comment."
    return None


def _review_output_problems(
    request: HumanStepRequestedPayload, result: StructuredOutput | None
) -> list[str]:
    """What is wrong with a review answer: it confirms or edits the reviewed result, a
    tool's value only as it is; an edit keeps the kind and versions."""
    problems: list[str] = []
    reviewed_input = request.reviewed_input()
    reviewed = reviewed_input.value if reviewed_input is not None else None
    if result is None:
        problems.append("A review answer confirms or edits the reviewed result.")
    elif reviewed is None:
        problems.append("The review input has no structured result to confirm or edit.")
    elif isinstance(reviewed, ToolValueOutput):
        # A tool's value, such as a release request, is confirmed as it is; the step
        # that made it is where it changes.
        if (
            not isinstance(result, ToolValueOutput)
            or result.value_kind is not reviewed.value_kind
            or result.value != reviewed.value
            or result.digest != reviewed.digest
        ):
            problems.append("A reviewed value is confirmed as it is, not edited.")
    elif (
        result.output_kind != reviewed.output_kind
        or getattr(result, "document", None) != getattr(reviewed, "document", None)
        or getattr(result, "label_list", None) != getattr(reviewed, "label_list", None)
        or getattr(result, "model", None) != getattr(reviewed, "model", None)
        or getattr(result, "documents", None) != getattr(reviewed, "documents", None)
    ):
        problems.append("The edited result must keep the reviewed result's kind and versions.")
    return problems
