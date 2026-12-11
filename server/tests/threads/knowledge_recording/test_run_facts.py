"""A Thread's path folded into the facts of a run (K-3, extended; built provisionally,
awaiting acceptance): each step's request with the entry that ended it, the values it used
by the entries that hold them, the files a tool read, and the LLM that actually ran an agent
turn. Synthetic logs with fictional IDs only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import AnnotationDestination, ValueKind
from dmw.data import GeneratedValue, RecordedFile, RecordedPlacement, RecordedToolCall
from dmw.kernel.ids import CollectionId, ConnectorId, HostOfferId, ItemId, TurnId, UserId
from dmw.kernel.json_forms import jcs_digest
from dmw.threads import ThreadBindings
from dmw.threads.domain.entries import (
    HostChangedPayload,
    HostingChange,
    HostingChangedPayload,
    HostingReason,
    SettingsChangedPayload,
)
from dmw.threads.domain.host_change_format import CarriedSettings
from dmw.threads.domain.tool_turn_entries import (
    ToolInputFile,
    ToolInputUse,
    ToolTurnRequestedPayload,
)
from dmw.threads.domain.turn_entries import StepOutputPayload, ToolCallPayload, ToolValueOutput
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.knowledge_recording.facts import data_output_at
from dmw.threads.knowledge_recording.run_facts import run_facts
from dmw.threads.protocol.turns import AgentRan
from tests.threads.log_builder import HOST, OTHER, WORKFLOW, LogBuilder
from tests.threads.services.mcp_calls.test_reviewed_annotation_proposals import AGENT, EDITED
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from pydantic import JsonValue

PLACEMENT: Final = RecordedPlacement(workflow=str(WORKFLOW), key="align")


def _tool_request(
    turn_id: TurnId, key: str, based_on: int, use: ToolInputUse
) -> ToolTurnRequestedPayload:
    request = built_in_tool_request(turn_id, step_key=key, based_on_entry=based_on)
    versions = request.versions_used.model_copy(update={"inputs": (use,)})
    return request.model_copy(update={"versions_used": versions})


def _use(name: str, entry: int | None) -> ToolInputUse:
    return ToolInputUse(
        input=name,
        source="input",
        selector_kind=None,
        selector_version=None,
        references_read=(),
        input_entry=entry,
    )


def _file_output(
    turn_id: TurnId, part: str, path: str, metadata: JsonValue = None
) -> StepOutputPayload:
    value: JsonValue = {"path": path} if metadata is None else {"path": path, "metadata": metadata}
    return StepOutputPayload(
        kind="step_output",
        turn_id=str(turn_id),
        part=part,
        output=ToolValueOutput(
            output_kind="value",
            value_kind=ValueKind.WORKSPACE_FILE,
            value=value,
            digest=jcs_digest(value),
        ),
    )


def test_a_file_one_tool_step_wrote_and_the_next_read_is_one_entry() -> None:
    log = LogBuilder().started(workflow=True)
    align, reslice = TurnId.generate(), TurnId.generate()
    first = log.appended(_tool_request(align, "align", 1, _use("image", None)), by_system=True)
    warp = log.appended(
        _file_output(align, "warp", "warp1.warp", {"global maximum": "4095"}), by_system=True
    )
    read = ToolInputFile(path="anatomy1.img", sha256=f"sha256:{'a' * 64}", size_bytes=3)
    log.appended(
        tool_turn_finished(align, first).model_copy(
            update={"output_entries": (warp,), "input_files": {"image": read}}
        ),
        by_system=True,
    )
    second = log.appended(_tool_request(reslice, "reslice", 4, _use("warp", warp)), by_system=True)
    log.appended(tool_turn_finished(reslice, second), by_system=True)
    thread = str(log.thread_id)

    facts = run_facts(log.entries, thread, {f"{thread}#{first}": PLACEMENT})

    aligned, resliced = facts.step_runs
    assert aligned.generated == (
        GeneratedValue(
            entry=f"{thread}#{warp}",
            part="warp",
            file=RecordedFile(path="warp1.warp", metadata={"global maximum": "4095"}),
        ),
    )
    assert resliced.used[0].entry == f"{thread}#{warp}"
    assert aligned.used[0].entry is None
    assert aligned.used[0].file is not None
    assert (aligned.used[0].file.path, aligned.used[0].file.sha256) == ("anatomy1.img", "a" * 64)
    # A tool turn's request records no placement; the Workflow's plan gives it, or none.
    assert (aligned.placement, resliced.placement) == (PLACEMENT, None)
    assert facts.workflow == str(WORKFLOW)
    assert facts.host == str(HOST)


def test_a_step_run_names_its_collection_versions_subject_and_each_values_source() -> None:
    """The run graph names a collection version as one and types what a step read (statement
    audit, gaps 4 and 10): the request's content, corpus and source versions and its subject
    keep their roles, and a value no entry holds keeps whether a selector computed it."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    glossary = f"{ItemId.generate()}@{'e' * 40}"
    selected = ToolInputUse(
        input="glossary",
        source="selector",
        selector_kind="item",
        selector_version=1,
        references_read=(glossary,),
        input_entry=None,
    )
    request = _tool_request(turn, "align", 1, selected)
    corpus = f"{CollectionId.generate()}@{'c' * 40}"
    subject = f"{ItemId.generate()}@{'d' * 40}#head"
    versions = request.versions_used.model_copy(
        update={"corpus_version": corpus, "subject": subject}
    )
    first = log.appended(request.model_copy(update={"versions_used": versions}), by_system=True)
    log.appended(tool_turn_finished(turn, first), by_system=True)

    (step_run,) = run_facts(log.entries, str(log.thread_id), {}).step_runs

    assert (step_run.content_version, step_run.corpus_version, step_run.subject) == (
        versions.content_version,
        corpus,
        subject,
    )
    assert not {versions.content_version, corpus, subject} & set(step_run.versions_used)
    assert [(value.source, value.references_read) for value in step_run.used] == [
        ("selector", (glossary,))
    ]


def test_an_agent_step_records_the_llm_that_ran_and_a_chat_turn_is_no_step_run() -> None:
    log = LogBuilder().started(workflow=True)
    chat, describe = TurnId.generate(), TurnId.generate()
    asked = log.requested(chat, step_key=None)
    log.finished(chat, asked)
    request = log.requested(describe, step_key="describe")
    output = log.appended(_file_output(describe, "result", "notes.md"), by_system=True)
    finished = log.finished(describe, request, output_entry=output)
    ran = AgentRan(name="Fictional agent", version="1.0", model_id="fictional-llm-2")
    entry = log.entries[finished - 1]
    log.entries[finished - 1] = entry.model_copy(
        update={"payload": entry.payload.model_copy(update={"agent": ran})}
    )

    facts = run_facts(log.entries, str(log.thread_id), {})

    (step_run,) = facts.step_runs
    assert step_run.kind == "agent"
    assert step_run.ran is not None
    assert step_run.ran.model == "fictional-llm-2"
    assert step_run.result == f"{log.thread_id}#{finished}"
    assert [value.entry for value in step_run.generated] == [f"{log.thread_id}#{output}"]


def _handed_off(log: LogBuilder, to: UserId) -> None:
    log.appended(
        HostChangedPayload(
            kind="host_changed",
            from_user=str(HOST),
            to_user=str(to),
            connector_id=str(ConnectorId.generate()),
            offer_id=str(HostOfferId.generate()),
        )
    )


def _tool_run(log: LogBuilder, key: str, use: ToolInputUse) -> int:
    turn = TurnId.generate()
    request = log.appended(_tool_request(turn, key, len(log.entries), use), by_system=True)
    log.appended(tool_turn_finished(turn, request), by_system=True)
    return request


def test_each_step_run_names_the_host_it_ran_for() -> None:
    """Review P1 (9 Dec): a hand-off changes the host from then on, not of earlier runs."""
    log = LogBuilder().started(workflow=True)
    _tool_run(log, "align", _use("image", None))
    _handed_off(log, OTHER)
    _tool_run(log, "reslice", _use("image", None))

    facts = run_facts(log.entries, str(log.thread_id), {})

    assert [step_run.host for step_run in facts.step_runs] == [str(HOST), str(OTHER)]
    assert facts.host == str(HOST)


def test_a_fork_is_a_run_of_its_own_hosted_by_whoever_forked() -> None:
    """Review P1 (9 Dec): the parent's step runs are the parent's run, not the fork's."""
    parent = LogBuilder().started(workflow=True)
    aligned = _tool_run(parent, "align", _use("image", None))
    fork = LogBuilder(first=len(parent.entries) + 1).forked(
        f"{parent.thread_id}#{len(parent.entries)}", by=OTHER
    )
    resliced = _tool_run(fork, "reslice", _use("warp", aligned))

    facts = run_facts([*parent.entries, *fork.entries], str(fork.thread_id), {})

    assert (facts.host, facts.started_by) == (str(OTHER), str(OTHER))
    (step_run,) = facts.step_runs
    assert (step_run.request, step_run.host) == (f"{fork.thread_id}#{resliced}", str(OTHER))
    # What it used from before the fork is named in the parent Thread.
    assert step_run.used[0].entry == f"{parent.thread_id}#{aligned}"


def test_a_persons_answer_ends_their_step_run_and_a_withdrawn_request_is_none() -> None:
    log = LogBuilder().started(workflow=True)
    withdrawn = log.human_step("review")
    turn = TurnId.generate()
    rerun = _tool_request(turn, "align", withdrawn, _use("image", None))
    log.appended(rerun.model_copy(update={"supersedes": withdrawn}), by_system=True)
    asked = log.human_step("review")
    answer = log.answered(asked)

    facts = run_facts(log.entries, str(log.thread_id), {})

    thread = log.thread_id
    people = [step_run for step_run in facts.step_runs if step_run.kind == "person"]
    assert [(p.request, p.result, p.outcome, p.performed_by) for p in people] == [
        (f"{thread}#{asked}", f"{thread}#{answer}", "answered", str(HOST))
    ]
    assert [value.entry for value in people[0].generated] == [f"{thread}#{answer}"]


def test_an_answer_after_a_workflow_switch_withdrew_its_request_settles_nothing() -> None:
    """Review r2 P2-1 (9 Dec): a Workflow switch withdraws the waiting review (F126), for
    every reader of the log: it is no step run, and its late answer is no knowledge data."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    request = log.requested(
        turn, step_key="annotate", required=True, destination=AnnotationDestination.KNOWLEDGE_DATA
    )
    output = log.step_output(turn, AGENT)
    log.finished(turn, request, output_entry=output)
    shown = next(entry.payload for entry in log.entries if entry.number == output)
    assert isinstance(shown, StepOutputPayload)
    waiting = log.human_step("review", reviews=shown)
    log.appended(
        WorkflowEventPayload(
            kind="workflow_event",
            event=WorkflowEventKind.STARTED,
            step_key=None,
            workflow=str(WORKFLOW),
            from_workflow=str(WORKFLOW),
            supersedes=waiting,
        )
    )
    late = log.answered(waiting, EDITED)

    facts = run_facts(log.entries, str(log.thread_id), {})

    assert [step_run.kind for step_run in facts.step_runs] == ["agent"]
    assert data_output_at(log.entries, late) is None


def test_step_times_use_the_server_clock_not_the_connectors() -> None:
    """Gap 6 (one clock): step run start and end times come from the request and finish
    entries' server `at`, ignoring the connector's clock on `TurnFinishedPayload` and
    `ToolTurnFinishedPayload`."""
    log = LogBuilder().started(workflow=True)
    agent_turn = TurnId.generate()
    req_agent = log.requested(agent_turn, step_key="extract")
    fin_agent = log.finished(agent_turn, req_agent)
    # Give the connector a wildly different clock; it must not enter RunFacts.
    connector_start = "2020-01-01T00:00:00Z"
    connector_end = "2020-01-01T00:05:00Z"
    agent_fin_entry = log.entries[fin_agent - 1]
    log.entries[fin_agent - 1] = agent_fin_entry.model_copy(
        update={
            "payload": agent_fin_entry.payload.model_copy(
                update={"started_at": connector_start, "finished_at": connector_end}
            )
        }
    )
    tool_turn = TurnId.generate()
    req_tool = log.appended(
        _tool_request(tool_turn, "convert", fin_agent, _use("image", None)), by_system=True
    )
    fin_tool = log.appended(
        tool_turn_finished(tool_turn, req_tool).model_copy(
            update={"started_at": connector_start, "finished_at": connector_end}
        ),
        by_system=True,
    )

    facts = run_facts(log.entries, str(log.thread_id), {})

    agent_step, tool_step = facts.step_runs
    assert (agent_step.requested_at, agent_step.ended_at) == (
        log.entries[req_agent - 1].at,
        log.entries[fin_agent - 1].at,
    )
    assert (tool_step.requested_at, tool_step.ended_at) == (
        log.entries[req_tool - 1].at,
        log.entries[fin_tool - 1].at,
    )


def test_agent_tool_calls_builtin_tool_and_server_version_are_folded() -> None:
    """Gap 2: an agent's DMW tool calls keep names, outcomes, server start times and
    references read only (no arguments or result summaries); a tool step keeps its built-in
    tool reference and server version."""
    log = LogBuilder().started(workflow=True)
    agent_turn = TurnId.generate()
    req = log.requested(agent_turn, step_key="extract")
    segment = f"{ItemId.generate()}@{'a' * 40}#head"
    call_at = datetime(2026, 12, 10, 12, 0, 5, tzinfo=UTC)
    ok_entry = log.appended(
        ToolCallPayload(
            kind="tool_call",
            turn_id=str(agent_turn),
            tool="read_source_text",
            arguments={"reference": segment, "secret_arg": "never in RDF"},
            outcome="ok",
            result_summary={"text": "never in RDF"},
            references_read=(segment, segment),
            started_at=call_at.isoformat(),
            duration_milliseconds=15,
        ),
        by_system=True,
    )
    fail_at = datetime(2026, 12, 10, 12, 0, 9, tzinfo=UTC)
    fail_entry = log.appended(
        ToolCallPayload(
            kind="tool_call",
            turn_id=str(agent_turn),
            tool="read_process_item",
            arguments={"item": "missing"},
            outcome="resource_not_found",
            result_summary={},
            references_read=(),
            started_at=fail_at.isoformat(),
            duration_milliseconds=4,
        ),
        by_system=True,
    )
    log.finished(agent_turn, req)
    tool_turn = TurnId.generate()
    req_tool = log.appended(
        _tool_request(tool_turn, "convert", len(log.entries), _use("image", None)), by_system=True
    )
    log.appended(tool_turn_finished(tool_turn, req_tool), by_system=True)
    thread = str(log.thread_id)

    agent_step, tool_step = run_facts(log.entries, thread, {}).step_runs

    assert agent_step.tool_calls == (
        RecordedToolCall(
            entry=f"{thread}#{ok_entry}",
            tool="read_source_text",
            outcome="ok",
            started_at=call_at,
            references_read=(segment,),
        ),
        RecordedToolCall(
            entry=f"{thread}#{fail_entry}",
            tool="read_process_item",
            outcome="resource_not_found",
            started_at=fail_at,
            references_read=(),
        ),
    )
    assert segment in agent_step.versions_used
    assert agent_step.server_version == "0.1.0-test"
    assert tool_step.builtin_tool == "builtin:fictional_convert@1"
    assert "builtin:fictional_convert@1" not in tool_step.versions_used
    assert tool_step.server_version == "0.1.0-test"


def test_collections_bound_after_a_turn_request_or_via_host_changes_are_collected() -> None:
    """PG2: a corpus bound via settings_changed (or a host/hosting change carrying settings)
    after a step's request has corpus_version=None is still recorded in RunFacts.collections,
    and a fork resets collections to its own bindings."""
    log = LogBuilder().started(workflow=True)
    turn = TurnId.generate()
    req = log.requested(turn, step_key="extract")
    corpus = CollectionId.generate()
    corpus_version = f"{corpus}@{'b' * 40}"
    source = CollectionId.generate()
    source_version = f"{source}@{'c' * 40}"
    started = log.entries[0].payload
    assert started.kind == "thread_started"
    log.appended(
        SettingsChangedPayload(
            kind="settings_changed",
            settings=started.settings,
            bindings=ThreadBindings(
                content_version=started.bindings.content_version,
                corpus_version=corpus_version,
                subject=None,
            ),
            previous_entry=req,
        )
    )
    log.appended(
        HostingChangedPayload(
            kind="hosting_changed",
            change=HostingChange.WENT_LIVE,
            connector_id=str(ConnectorId.generate()),
            reason=HostingReason.ATTACHED,
            format=2,
            settings=CarriedSettings(
                settings=started.settings,
                bindings=ThreadBindings(
                    content_version=started.bindings.content_version,
                    corpus_version=corpus_version,
                    subject=None,
                    source_version=source_version,
                ),
            ),
        )
    )
    log.appended(
        ToolCallPayload(
            kind="tool_call",
            turn_id=str(turn),
            tool="search_corpus",
            arguments={"query": "fictional"},
            outcome="ok",
            result_summary={"hits": 0},
            references_read=(corpus_version,),
            started_at=datetime(2026, 12, 10, 12, 0, 5, tzinfo=UTC).isoformat(),
            duration_milliseconds=5,
        ),
        by_system=True,
    )
    log.finished(turn, req)

    facts = run_facts(log.entries, str(log.thread_id), {})

    assert facts.step_runs[0].corpus_version is None
    assert str(corpus) in facts.collections
    assert str(source) in facts.collections
    assert corpus_version in facts.step_runs[0].versions_used
    assert corpus_version in facts.step_runs[0].tool_calls[0].references_read


def test_extraction_result_flag_follows_data_output_at() -> None:
    """Gap 8: only outputs recorded as knowledge data (`data_output_at`) set
    `GeneratedValue.extraction_result`; content-destination annotations and tools do not."""
    log = LogBuilder().started(workflow=True)
    # 1. Knowledge-data agent output + person review: both are extraction results.
    t1 = TurnId.generate()
    r1 = log.requested(t1, step_key="annotate", destination=AnnotationDestination.KNOWLEDGE_DATA)
    o1 = log.step_output(t1, AGENT)
    log.finished(t1, r1, output_entry=o1)
    shown = next(e.payload for e in log.entries if e.number == o1)
    assert isinstance(shown, StepOutputPayload)
    review_req = log.human_step("review", reviews=shown)
    log.answered(review_req, EDITED)
    # 2. Content-destination agent output: kept from knowledge data, so extraction_result=False.
    t2 = TurnId.generate()
    r2 = log.requested(t2, step_key="draft", destination=AnnotationDestination.CONTENT_CHANGE_SET)
    o2 = log.step_output(t2, AGENT)
    log.finished(t2, r2, output_entry=o2)

    facts = run_facts(log.entries, str(log.thread_id), {})

    assert [(s.step_key, s.generated[0].extraction_result) for s in facts.step_runs] == [
        ("annotate", True),
        ("review", True),
        ("draft", False),
    ]
