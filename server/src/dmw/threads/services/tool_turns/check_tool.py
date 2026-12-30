"""`builtin:run_checks@1`: the checks as a tool step (processes.md P-3, V14, E3).

It checks the head of the change set its input names with module B's check run (SHACL
shapes, competency questions, consistency and unsatisfiable classes, through D's check
contract), and outputs the report as a `check_report`. Without a change set it checks the
merged model version the Thread is bound to, as a release's gate (V14). Given instance data
instead, it runs the check that data's acceptance runs (E3): the terms, the reasoning, then
the shapes, at the data's own model version, and asks that version's competency questions
without their expected answers: each says whether the data answers it, and none gates. It
writes only its check run, so it is run again after a stop.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ValueKind
from dmw.content.public.project import CheckStart, requested_run
from dmw.kernel.checks import CheckKind, question_answer
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.domain.turn_entries import InstanceDataSet
from dmw.threads.preparation.step_catalogue.catalogue import (
    CHECK_REPORT_OUTPUT,
    CHECKED_CHANGE_SET_INPUT,
    CHECKED_INSTANCE_DATA_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import CheckRun
    from dmw.content.public.services import VersionChecks
    from dmw.kernel.checks import CheckResult
    from dmw.kernel.ids import ProjectId
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload


async def check_outputs(
    content: ContentModule, request: ToolTurnRequestedPayload, *, project_id: ProjectId
) -> dict[str, ToolValue]:
    """`run_checks`: a change set's head, instance data as its acceptance checks it (E3),
    or without either the bound model version. A change set or data model version its input
    names is one of the Run's project (`ContentModule.reads_for`)."""
    checked = request.run.inputs.get(CHECKED_CHANGE_SET_INPUT)
    instance_data = request.run.inputs.get(CHECKED_INSTANCE_DATA_INPUT)
    if checked is not None and instance_data is not None:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "run_checks checks a change set or instance data, not both.",
            details={"input": CHECKED_INSTANCE_DATA_INPUT},
        )
    if instance_data is not None:
        report = await instance_data_report_value(
            content, instance_data.value, project_id=project_id
        )
    elif checked is None:
        version = CollectionVersionRef.parse(request.versions_used.content_version)
        checks = await content.project_change_sets.model_version_checks(version)
        report = version_check_report_value(version, checks)
    else:
        change_set_id = (
            checked.value.get("change_set_id") if isinstance(checked.value, dict) else None
        )
        if not isinstance(change_set_id, str):
            raise DmwError(
                ErrorCode.OUTPUT_INVALID,
                "run_checks reads a change set from its input.",
                details={"input": CHECKED_CHANGE_SET_INPUT},
            )
        reads, checked_id = content.reads_for(project_id), ChangeSetId.parse(change_set_id)
        run = requested_run(await reads.run_checks(checked_id, CheckStart.REQUESTED))
        report = check_report_value(run)
    return {
        CHECK_REPORT_OUTPUT: ToolValue(
            kind=ValueKind.CHECK_REPORT, value=report, digest=tool_value_digest(report)
        )
    }


def check_report_value(run: CheckRun) -> JsonValue:
    """A check run as a `check_report` value: overall status, what was checked, and each
    result with its findings; the process graph's results apart, when it was checked
    (process-governance.md PG-3)."""
    report = run.report
    value: dict[str, JsonValue] = {
        "status": run.status.value,
        "change_set_id": str(run.change_set_id),
        "check_run_id": str(run.check_run_id),
        "version": str(run.version),
        "engine": report.engine,
        "asserted_triple_count": report.asserted_triple_count,
        "inferred_triple_count": report.inferred_triple_count,
        "results": [_result_value(result) for result in report.results],
    }
    if run.process_report is not None:
        value["process_results"] = [_result_value(result) for result in run.process_report.results]
    return value


def version_check_report_value(version: CollectionVersionRef, checks: VersionChecks) -> JsonValue:
    """The checks of a merged model version as a `check_report` value: the model's results,
    which decide the status, and the process graph's beside them."""
    model = checks.model
    return {
        "status": model.status.value,
        "version": str(version),
        "engine": model.engine,
        "asserted_triple_count": model.asserted_triple_count,
        "inferred_triple_count": model.inferred_triple_count,
        "results": [_result_value(result) for result in model.results],
        "process_results": [_result_value(result) for result in checks.process.results],
    }


async def instance_data_report_value(
    content: ContentModule, value: JsonValue, *, project_id: ProjectId
) -> JsonValue:
    """Instance data's checks as a `check_report` value (E3): module B's check, the one its
    acceptance runs, at its own data model version and in the engine's own reasoning profile,
    which the report's `engine` names, with each statement's claim (R6). `status` is the
    acceptance gate's verdict, so a report without the reasoning reads `cannot_run`; the
    problems are what keeps it from passing, the terms gate's and interpretive claims among
    them. The tool takes no profile: a parameter without a default would be a required input
    of every Workflow that checks, and the only other profile, OWL 2 DL, cannot run yet (R8)."""
    try:
        data = InstanceDataSet.stored(value)
    except DmwError as error:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "run_checks reads instance data from its input.",
            details={"input": CHECKED_INSTANCE_DATA_INPUT},
        ) from error
    model = CollectionVersionRef.parse(data.model)
    version = await content.reads_for(project_id).content_version(model)
    checked = await content.instance_data.check(
        version,
        prefixes="",
        statements=["\n".join(statement.triples) for statement in data.statements],
        claims=[statement.claim for statement in data.statements],
        version_questions=True,
    )
    report = checked.report
    return {
        "status": checked.status.value,
        "version": str(version),
        "engine": report.engine if report is not None else None,
        "asserted_triple_count": report.asserted_triple_count if report is not None else 0,
        "inferred_triple_count": report.inferred_triple_count if report is not None else None,
        "results": [] if report is None else [_answered_value(result) for result in report.results],
        "problems": [
            {"index": problem.index, "reason": problem.reason} for problem in checked.problems
        ],
    }


def _answered_value(result: CheckResult) -> JsonValue:
    """A result of instance data's check: a question with how far the data answers it."""
    value = _result_value(result)
    if result.kind is CheckKind.COMPETENCY_QUESTION:
        value["answer"] = question_answer(result).value
    return value


def _result_value(result: CheckResult) -> dict[str, JsonValue]:
    return {
        "check_id": result.check_id,
        "kind": result.kind.value,
        "status": result.status.value,
        "title": result.title,
        "summary": result.summary,
        "cannot_run_reason": (result.cannot_run_reason.value if result.cannot_run_reason else None),
        "finding_count": result.finding_count,
        "findings": [
            {
                "message": finding.message,
                "severity": finding.severity.value,
                "focus": finding.focus,
                "rule": finding.rule,
            }
            for finding in result.findings
        ],
        "rule_set": (
            {"name": result.rule_set.name, "rules": list(result.rule_set.rules)}
            if result.rule_set is not None
            else None
        ),
    }
