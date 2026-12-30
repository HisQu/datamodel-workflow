"""Spec: threads.md, "Invariants": a Run has one start, its path's first entry. A start entry after
it begins again on the Workflow and content version it names, and the path goes on from there;
whose Run it is, its host, title, settings and data stay the first start's, in the view and in the
facts of the run. Synthetic logs with fictional IDs only."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.kernel.ids import CollectionId, ItemId, ProjectId, TurnId
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import ThreadStartedPayload
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.domain.path_view import fold_path
from dmw.threads.domain.turn_entries import StepOutputPayload
from dmw.threads.domain.workflow_event_entries import WorkflowEventKind, WorkflowEventPayload
from dmw.threads.knowledge_recording.run_facts import run_facts
from tests.threads.log_builder import CONTENT_VERSION, OTHER, OUTLINE, WORKFLOW, LogBuilder
from tests.threads.services.mcp_calls.test_reviewed_annotation_proposals import AGENT

if TYPE_CHECKING:
    from dmw.threads.domain.entries import ThreadEntry


def _another() -> str:
    return str(VersionRef(item_id=ItemId.generate(), version=WORKFLOW.version))


def _switch(before: str, after: str) -> WorkflowEventPayload:
    return WorkflowEventPayload(
        kind="workflow_event",
        event=WorkflowEventKind.STARTED,
        step_key=None,
        workflow=after,
        from_workflow=before,
    )


def _path() -> list[ThreadEntry]:
    """A Run that goes live, runs a step whose result waits for a person, and switches its
    Workflow; then a fork of it."""
    run, turn = LogBuilder().started(workflow=True, input_values={"note": "Ada"}), TurnId.generate()
    run.attached()
    request = run.requested(turn, step_key="annotate", required=True)
    output = run.step_output(turn, AGENT)
    run.finished(turn, request, output_entry=output)
    shown = run.entries[output - 1].payload
    assert isinstance(shown, StepOutputPayload)
    run.human_step("review", reviews=shown)
    run.appended(_switch(str(WORKFLOW), _another()))
    last = len(run.entries)
    return [*run.entries, *LogBuilder(first=last + 1).forked(f"{run.thread_id}#{last}").entries]


def test_a_path_with_a_later_start_goes_on_and_stays_the_first_starts() -> None:
    whole = _path()
    first = whole[0].payload
    assert isinstance(first, ThreadStartedPayload)
    version = str(replace(CONTENT_VERSION, collection_id=CollectionId.generate()))
    bindings = first.bindings.model_copy(update={"content_version": version})
    later = ThreadStartedPayload(
        kind="thread_started",
        project_id=str(ProjectId.generate()),
        title="Another title",
        host=str(OTHER),
        bindings=bindings.model_copy(update={"corpus_version": version}),
        workflow=_another(),
        settings=first.settings.model_copy(update={"permission_profile": "another"}),
        input_values={"note": "Another"},
    )
    assert run_facts(whole, whole[0].thread_id, {}).project_id == first.project_id  # a fork's
    same = LogBuilder(first=2)
    same.appended(later.model_copy(update={"workflow": first.workflow}))
    again = fold_path([whole[0], *same.entries], OUTLINE, first_own_number=1)
    assert again.start_values == first.input_values
    for length in range(1, len(whole) + 1):
        log = LogBuilder(first=length + 1)
        log.appended(later)
        begun = fold_path([*whole[:length], *log.entries], OUTLINE, first_own_number=1)
        log.attached()
        turn = TurnId.generate()
        log.finished(turn, log.requested(turn, step_key="extract"))
        log.appended(_switch(str(later.workflow), str(WORKFLOW)))
        path = [*whole[:length], *log.entries]

        view = fold_path(path, OUTLINE, first_own_number=1)
        facts = run_facts(path, whole[0].thread_id, {})

        assert (begun.workflow, begun.state) == (later.workflow, ThreadState.SAVED)
        assert (begun.open_turn, begun.open_human_step, begun.start_values) == (None, None, {})
        assert (view.workflow, view.state) == (str(WORKFLOW), ThreadState.LIVE)
        for each in (begun, view):
            assert (each.project_id, each.host) == (first.project_id, first.host)
            assert (each.title, each.settings) == (first.title, first.settings)
            assert each.bindings == bindings
        assert (facts.project_id, facts.host) == (first.project_id, first.host)
        start = whole[-1] if length == len(whole) else whole[0]  # the fork's, once it is made
        assert facts.started_at == start.at
