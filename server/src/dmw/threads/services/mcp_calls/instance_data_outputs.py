"""Instance data from an agent step's draft file (threads.md T-3b; knowledge-data.md K-9).

The draft is read from the host's connector, then checked by one function for both tools:
`check_instance_data` returns its problems by line and its coverage and records nothing;
`submit_instance_data` records the output only when there is no problem. So the check the
agent runs on its own is exactly the one its submission passes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.turn_entries import InstanceDataSet, OutputKind
from dmw.threads.protocol.draft_messages import DraftText, DraftUnavailable, DraftUnavailableReason
from dmw.threads.services.output_checks.instance_data_drafts import (
    coverage,
    read_instance_data_draft,
)
from dmw.threads.services.output_checks.instance_data_submission import (
    anchored_evidence,
    model_problems,
    recorded_statements,
)
from dmw.threads.services.output_checks.selection_anchoring import (
    anchored_documents,
    selection_anchors,
    subject_scope,
)

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.services.dependencies import HubControl
    from dmw.threads.services.mcp_calls.mcp_tool_calls import ActiveTurn
    from dmw.threads.services.output_checks.instance_data_drafts import InstanceDataDraft

_UNAVAILABLE = {
    DraftUnavailableReason.NO_TURN: "The host's PC runs no turn with this draft any more.",
    DraftUnavailableReason.NO_FILE: (
        "The draft file is not there, or is not a plain file: write it at the path this turn names."
    ),
    DraftUnavailableReason.TOO_LARGE: "The draft file is larger than DMW reads in one turn.",
    DraftUnavailableReason.NOT_TEXT: "The draft file is not UTF-8 text.",
}


@dataclass(frozen=True, slots=True)
class CheckedInstanceDataDraft:
    """The draft's problems, each by line, its coverage, and the output it records once it
    has no problem (`None` while it has any)."""

    problems: list[JsonValue]
    coverage: dict[str, JsonValue]
    output: InstanceDataSet | None


async def read_draft(hub: HubControl, active: ActiveTurn) -> InstanceDataDraft:
    """The turn's draft file, as its host's connector reads it."""
    if active.request.draft is None:
        raise DmwError(
            ErrorCode.TOOL_NOT_ALLOWED,
            "This turn's step writes no draft file.",
            details={"tool": "check_instance_data"},
        )
    connector = active.turn.connector_id
    if connector is None:
        raise DmwError(ErrorCode.CONNECTOR_OFFLINE, "The turn's connector is not connected now.")
    answer = await hub.read_draft(connector, str(active.turn.turn_id))
    if isinstance(answer, DraftText):
        return read_instance_data_draft(
            answer.text, sha256=answer.sha256, size_bytes=answer.size_bytes
        )
    if isinstance(answer, DraftUnavailable):
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            _UNAVAILABLE[answer.reason],
            details={"problems": [{"line": None, "reason": _UNAVAILABLE[answer.reason]}]},
        )
    raise DmwError(
        ErrorCode.CONNECTOR_OFFLINE,
        "The host's connector did not answer for the draft file; try again.",
        details={"reason": answer.value},
    )


async def check_draft(
    content: ContentModule,
    active: ActiveTurn,
    draft: InstanceDataDraft,
    *,
    document: VersionRef | None,
    maximum_statements: int,
) -> CheckedInstanceDataDraft:
    """The submission's whole check on a draft: the target document, the number of
    statements, every line read, every quote anchored in the subject, then the data model's
    terms and shapes (module B)."""
    expected = active.request.expected_output
    if expected.kind is not OutputKind.INSTANCE_DATA:
        raise DmwError(
            ErrorCode.TOOL_NOT_ALLOWED,
            "This turn's step does not ask for instance data.",
            details={"tool": "submit_instance_data"},
        )
    target = document or (
        VersionRef.parse(expected.document) if expected.document is not None else None
    )
    scope = subject_scope(active.request.versions_used)
    whole: list[JsonValue] = []
    if target is None:
        whole.append({"line": None, "reason": "The Thread binds no subject document."})
    elif scope is not None and target != scope.document:
        whole.append({"line": None, "reason": "The document differs from the subject segment."})
    if not draft.statements or len(draft.statements) > maximum_statements:
        whole.append({"line": None, "reason": f"Between 1 and {maximum_statements} statements."})
    if target is None or whole:
        return CheckedInstanceDataDraft(
            problems=[*whole, *draft.problems], coverage=coverage([]), output=None
        )
    sources = await selection_anchors(content, active.request.versions_used, target)
    evidence, indexed = anchored_evidence(
        next(iter(sources.documents.values())),
        sources.default,
        draft.statements,
        scope=scope,
        sources=sources,
    )
    model = CollectionVersionRef.parse(active.request.versions_used.content_version)
    checked = await content.instance_data.check(
        model,
        prefixes=draft.prefixes,
        statements=[statement.turtle for statement in draft.statements],
    )
    indexed.extend(model_problems(checked))
    problems = [*draft.problems, *draft.located(indexed)]
    problems.sort(key=_line_order)
    if problems:
        return CheckedInstanceDataDraft(
            problems=problems, coverage=coverage(checked.statements), output=None
        )
    navigation = (expected.document if sources.selection else None) or str(target)
    return CheckedInstanceDataDraft(
        problems=[],
        coverage=coverage(checked.statements),
        output=InstanceDataSet(
            output_kind="instance_data",
            document=navigation,
            documents=anchored_documents(
                [span.segment for spans in evidence for span in spans], navigation
            ),
            model=str(model),
            statements=recorded_statements(draft.statements, evidence, checked),
        ),
    )


def _line_order(problem: JsonValue) -> int:
    line = problem.get("line") if isinstance(problem, dict) else None
    return line if isinstance(line, int) else 0
