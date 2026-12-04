"""The submission's whole check of an agent step's instance-data draft (threads.md T-3b;
knowledge-data.md K-9), one function for both tools: `check_instance_data` returns the
problems by line and the coverage and records nothing; `submit_instance_data` records the
output only when there is no problem. So the check the agent runs on its own is exactly the
one its submission passes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.domain.turn_entries import InstanceDataSet, OutputKind
from dmw.threads.services.output_checks.instance_data_drafts import coverage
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
    from dmw.threads.domain.turn_entries import TurnRequestedPayload
    from dmw.threads.services.output_checks.instance_data_drafts import InstanceDataDraft


MAXIMUM_LISTED_PROBLEMS: Final = 20
"""Problems one check lists; with quotes of up to 2,000 characters they stay well inside a
tool result (`threads.mcp_endpoint.maximum_tool_result_characters`)."""


@dataclass(frozen=True, slots=True)
class CheckedInstanceDataDraft:
    """The draft's problems, each by line, its coverage, and the output it records once it
    has no problem (`None` while it has any)."""

    problems: list[JsonValue]
    coverage: dict[str, JsonValue]
    output: InstanceDataSet | None


async def check_draft(
    content: ContentModule,
    request: TurnRequestedPayload,
    draft: InstanceDataDraft,
    *,
    document: VersionRef | None,
    maximum_statements: int,
) -> CheckedInstanceDataDraft:
    """The submission's whole check on a draft: the target document, the number of
    statements, every line read, every quote anchored in the subject, then the data model's
    terms and shapes (module B)."""
    expected = request.expected_output
    if expected.kind is not OutputKind.INSTANCE_DATA:
        raise DmwError(
            ErrorCode.TOOL_NOT_ALLOWED,
            "This turn's step does not ask for instance data.",
            details={"tool": "submit_instance_data"},
        )
    target = document or (
        VersionRef.parse(expected.document) if expected.document is not None else None
    )
    scope = subject_scope(request.versions_used)
    whole: list[JsonValue] = []
    if target is None:
        whole.append({"line": None, "reason": "The Thread binds no subject document."})
    elif scope is not None and target != scope.document:
        whole.append({"line": None, "reason": "The document differs from the subject segment."})
    if not draft.statements or len(draft.statements) > maximum_statements:
        whole.append({"line": None, "reason": f"Between 1 and {maximum_statements} statements."})
    if target is None or whole:
        return CheckedInstanceDataDraft(
            problems=_listed([*whole, *draft.problems]), coverage=coverage([]), output=None
        )
    sources = await selection_anchors(content, request.versions_used, target)
    evidence, indexed = anchored_evidence(
        next(iter(sources.documents.values())),
        sources.default,
        draft.statements,
        scope=scope,
        sources=sources,
    )
    model = CollectionVersionRef.parse(request.versions_used.content_version)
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
            problems=_listed(problems), coverage=coverage(checked.statements), output=None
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


def _listed(problems: list[JsonValue]) -> list[JsonValue]:
    """The first problems by line, and a count of the rest: a draft's lines are not capped,
    so a long one can carry problems past what a tool's result holds, and the agent then gets
    none to act on. It fixes these and checks again."""
    if len(problems) <= MAXIMUM_LISTED_PROBLEMS:
        return problems
    rest = len(problems) - MAXIMUM_LISTED_PROBLEMS
    more: JsonValue = {
        "line": None,
        "reason": f"{rest} more problems are not listed: fix these, then check again.",
    }
    return [*problems[:MAXIMUM_LISTED_PROBLEMS], more]


def _line_order(problem: JsonValue) -> int:
    line = problem.get("line") if isinstance(problem, dict) else None
    return line if isinstance(line, int) else 0
