"""Competency questions an audit of an accepted statement asks the run and merge graphs
(mapping `dmw-run-provenance@6`; built provisionally, awaiting acceptance), each with its
complete expected answer: which item a used version is of, without a content version's graph
(statement audit, gap 9); the content version a step read is the one a merge made (gap 4);
what each source a step read is (gap 10); which versions a merged content version selects
(gap 5); which DMW tools each step run called and which built-in tool version a tool step
ran (gap 2); and whether every covering approval ended before the step run started by the
server's clock (gap 6). Fictional facts only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pyoxigraph

from dmw.content.public.reviews import ReviewDecisionId
from dmw.data import (
    CurationDecision,
    CurationDecisionId,
    CurationDecisionKind,
    GeneratedValue,
    KnowledgeIris,
    MergeFacts,
    RecordedApproval,
    RecordedPlacement,
    RecordedRoute,
    RecordedToolCall,
    RunFacts,
    StepRunFacts,
    UsedValue,
    acceptance_quads,
    merge_provenance_quads,
    run_provenance_quads,
)
from dmw.data.knowledge.graphs.provenance import provenance_quads
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ThreadId, UserId
from dmw.kernel.rdf import canonical_n_quads
from dmw.kernel.refs import CollectionVersionRef, SegmentRef, ThreadEntryRef, VersionRef
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.kernel.rdf import Quad

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
THREAD: Final = ThreadId.parse(fictional.THREAD)
CHANGE_SET: Final = str(ChangeSetId.generate())
CONTENT: Final = CollectionId.generate()
CORPUS: Final = f"{CollectionId.generate()}@{'a' * 40}"
GUIDELINE: Final = f"{ItemId.generate()}@{'b' * 40}"
PICKED: Final = f"{ItemId.generate()}@{'c' * 40}"
HEAD_SEGMENT: Final = f"{fictional.DOCUMENT}#head"
ENTRY_SEGMENT: Final = f"{fictional.DOCUMENT}#subentry.1"
REQUEST: Final = ThreadEntryRef(THREAD, 4)
CHECK_REQUEST: Final = ThreadEntryRef(THREAD, 7)
APPROVAL: Final = str(ReviewDecisionId.generate())
APPROVER: Final = str(UserId.generate())

PREFIXES: Final = """
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX dmwp: <https://w3id.org/hisqu/dmw/process#>
PREFIX dmwt: <https://w3id.org/hisqu/dmw/terms#>
PREFIX prov: <http://www.w3.org/ns/prov#>
PREFIX schema: <https://schema.org/>
"""


def _content(commit: str) -> str:
    return f"{CONTENT}@{commit * 40}"


def _run() -> RunFacts:
    """One agent step at the content version a merge made: it reads the subject's head
    segment, a guideline a binding selected, a text a binding cut from the document at that
    content version, earlier results a selector found none of, an intent the run gave and an
    item a person picked."""
    extract = StepRunFacts(
        kind="agent",
        step_key="extract",
        request=str(REQUEST),
        result=f"{fictional.THREAD}#6",
        outcome="completed",
        placement=RecordedPlacement(workflow=fictional.WORKFLOW, key="extract"),
        step=fictional.STEP,
        versions_used=(fictional.PROMPT,),
        content_version=_content("3"),
        corpus_version=CORPUS,
        subject=HEAD_SEGMENT,
        used=(
            UsedValue(input="earlier", entry=None, source="selector"),
            UsedValue(
                input="guideline", entry=None, references_read=(GUIDELINE,), source="selector"
            ),
            UsedValue(input="intent", entry=None, source="input"),
            # A person picked an item for this input: the run gave it, read from that version.
            UsedValue(input="picked", entry=None, references_read=(PICKED,), source="input"),
            UsedValue(
                input="text",
                entry=None,
                references_read=(ENTRY_SEGMENT, _content("3")),
                source="selector",
            ),
        ),
        generated=(GeneratedValue(entry=f"{fictional.THREAD}#5", part="result"),),
        tool_calls=(
            RecordedToolCall(
                entry=f"{fictional.THREAD}#10",
                tool="read_source_text",
                outcome="ok",
                started_at=fictional.AT + timedelta(seconds=5),
                references_read=(HEAD_SEGMENT,),
            ),
            RecordedToolCall(
                entry=f"{fictional.THREAD}#11",
                tool="read_process_item",
                outcome="resource_not_found",
                started_at=fictional.AT + timedelta(seconds=9),
                references_read=(),
            ),
        ),
        server_version="0.9.2",
        route=RecordedRoute(kind="agent", name="fictional-agent", requested_model=None),
        host=fictional.HOST,
        requested_at=fictional.AT,
        ended_at=fictional.AT + timedelta(seconds=30),
    )
    check = StepRunFacts(
        kind="tool",
        step_key="check",
        request=str(CHECK_REQUEST),
        result=f"{fictional.THREAD}#9",
        outcome="completed",
        placement=RecordedPlacement(workflow=fictional.WORKFLOW, key="check"),
        step=fictional.REVIEW_STEP,
        versions_used=(),
        builtin_tool="builtin:check_instance_data@1",
        content_version=_content("3"),
        used=(UsedValue(input="instance_data", entry=f"{fictional.THREAD}#5"),),
        generated=(GeneratedValue(entry=f"{fictional.THREAD}#8", part="report"),),
        server_version="0.9.2",
        host=fictional.HOST,
        requested_at=fictional.AT + timedelta(seconds=31),
        ended_at=fictional.AT + timedelta(seconds=35),
    )
    return RunFacts(
        project_id=fictional.PROJECT,
        thread_id=fictional.THREAD,
        host=fictional.HOST,
        started_by=fictional.HOST,
        started_at=fictional.AT,
        workflow=fictional.WORKFLOW,
        step_runs=(extract, check),
    )


def _merge() -> MergeFacts:
    """The merge that made the run's content version: it changed the guideline and the
    prompt, with an approval of the prompt before the step run started."""
    return MergeFacts(
        project_id=fictional.PROJECT,
        change_set_id=CHANGE_SET,
        base=_content("1"),
        head=_content("2"),
        merged=_content("3"),
        curator=fictional.REVIEWER,
        merged_at=fictional.AT - timedelta(minutes=5),
        approvals=(
            RecordedApproval(
                approval_id=APPROVAL,
                curator=APPROVER,
                approved_at=fictional.AT - timedelta(minutes=10),
                covered=(fictional.PROMPT, GUIDELINE),
            ),
        ),
        changed=tuple(sorted((GUIDELINE, fictional.PROMPT))),
        check_runs=(),
    )


def _rows(query: str, quads: Iterable[Quad]) -> set[tuple[str, ...]]:
    store = pyoxigraph.Store()
    store.load(canonical_n_quads(list(quads)), pyoxigraph.RdfFormat.N_QUADS)
    solutions = store.query(PREFIXES + query, use_default_graph_as_union=True)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    return {tuple(term.value for term in solution if term is not None) for solution in solutions}


def _version(text: str) -> str:
    return IRIS.item_version(VersionRef.parse(text)).value


def _item(text: str) -> str:
    return IRIS.item(VersionRef.parse(text).item_id).value


STEP_RUN: Final = IRIS.step_run(REQUEST, "extract").value
CHECK_STEP_RUN: Final = IRIS.step_run(CHECK_REQUEST, "check").value
CONTENT_VERSION: Final = IRIS.collection_version(CollectionVersionRef.parse(_content("3"))).value

ITEM_OF_EACH_VERSION_USED: Final = """
SELECT ?version ?item WHERE {
  { ?stepRun prov:used ?version } UNION { ?stepRun prov:used/prov:wasDerivedFrom ?version }
  ?stepRun dcterms:type dmwt:StepRun .
  ?version dmwp:versionOf ?item .
}
"""
"""Gap 9: the item of each version a step run used or read through an input, from the run
graph alone, so a version no content version holds is still matched to its item."""


def test_each_version_a_step_run_used_names_its_item_in_the_run_graph() -> None:
    assert _rows(ITEM_OF_EACH_VERSION_USED, run_provenance_quads(_run(), IRIS)) == {
        (_version(text), _item(text))
        for text in (fictional.STEP, fictional.REVIEW_STEP, fictional.PROMPT, GUIDELINE, PICKED)
    }


MERGE_OF_THE_CONTENT_VERSION_READ: Final = """
SELECT ?stepRun ?merge WHERE {
  ?stepRun dcterms:type dmwt:StepRun ; prov:used ?contentVersion .
  ?contentVersion a dmwp:ContentVersion .
  ?merge dcterms:type dmwt:Merge ; prov:generated ?contentVersion .
}
"""
"""Gap 4: the merge that made the content version a step run read; the run and merge graphs
name that content version alike."""


def test_the_content_version_a_step_read_joins_the_merge_that_made_it() -> None:
    quads = [*run_provenance_quads(_run(), IRIS), *merge_provenance_quads(_merge(), IRIS)]
    merge = IRIS.merge(ChangeSetId.parse(CHANGE_SET)).value
    assert _rows(MERGE_OF_THE_CONTENT_VERSION_READ, quads) == {
        (STEP_RUN, merge),
        (CHECK_STEP_RUN, merge),
    }


KIND_OF_EACH_SOURCE_READ: Final = """
SELECT ?source ?kind WHERE {
  ?stepRun dcterms:type dmwt:StepRun .
  {
    ?stepRun prov:used ?source
  } UNION {
    ?stepRun prov:used/prov:wasDerivedFrom ?source
  } UNION {
    ?stepRun (prov:used|prov:used/prov:wasDerivedFrom)/dcterms:isPartOf ?source
  }
  VALUES ?kind {
    dmwp:Document dmwp:Segment dmwp:ContentVersion dmwp:Corpus dmwt:GivenValue dmwt:SelectorValue
  }
  { ?source a ?kind } UNION { ?source dcterms:type ?kind }
}
"""
"""Gap 10: what each source a step run read is: a document version, a segment of one, a
content or corpus version, a value the run gave or one a selector computed."""


def test_each_source_a_step_run_read_says_what_it_is() -> None:
    def segment(text: str) -> str:
        return IRIS.segment(SegmentRef.parse(text)).value

    def value(name: str) -> str:
        return IRIS.step_run_input(REQUEST, "extract", name).value

    process, terms = "https://w3id.org/hisqu/dmw/process#", "https://w3id.org/hisqu/dmw/terms#"
    corpus = IRIS.collection_version(CollectionVersionRef.parse(CORPUS)).value
    assert _rows(KIND_OF_EACH_SOURCE_READ, run_provenance_quads(_run(), IRIS)) == {
        (_version(fictional.DOCUMENT), f"{process}Document"),
        (segment(HEAD_SEGMENT), f"{process}Segment"),
        (segment(ENTRY_SEGMENT), f"{process}Segment"),
        (CONTENT_VERSION, f"{process}ContentVersion"),
        (corpus, f"{process}Corpus"),
        (value("earlier"), f"{terms}SelectorValue"),
        (value("guideline"), f"{terms}SelectorValue"),
        (value("text"), f"{terms}SelectorValue"),
        (value("intent"), f"{terms}GivenValue"),
        (value("picked"), f"{terms}GivenValue"),
    }


VERSIONS_A_MERGE_MADE_SELECTED: Final = """
SELECT ?item ?version ?head WHERE {
  ?merge dcterms:type dmwt:Merge ; prov:generated ?merged ; prov:used ?head .
  ?merged dmwp:selects ?version .
  ?version dmwp:versionOf ?item ; dmwp:touchedIn ?head .
}
"""
"""Gap 5 (decision Q12: selection in a context, no current version): which version of each
item the content version a merge made selects, and the change set head that changed it."""


def test_a_merged_content_version_selects_the_changed_versions_at_the_merged_head() -> None:
    head = IRIS.collection_version(CollectionVersionRef.parse(_content("2"))).value
    assert _rows(VERSIONS_A_MERGE_MADE_SELECTED, merge_provenance_quads(_merge(), IRIS)) == {
        (_item(text), _version(text), head) for text in (GUIDELINE, fictional.PROMPT)
    }


DMW_TOOLS_CALLED_BY_EACH_STEP: Final = """
SELECT ?stepRun ?tool ?status ?error ?startedAt ?read WHERE {
  ?call dcterms:type dmwt:ToolCall ;
        dcterms:isPartOf ?stepRun ;
        schema:name ?tool ;
        schema:actionStatus ?status ;
        prov:startedAtTime ?startedAt .
  OPTIONAL { ?call schema:error ?error }
  OPTIONAL { ?call prov:used ?read }
}
"""
"""Gap 2 (G2): which DMW tools each step run called, with outcome, problem code if failed,
server start time, and what each read."""


def test_each_dmw_tool_call_names_its_tool_outcome_start_time_and_reads() -> None:
    segment = IRIS.segment(SegmentRef.parse(HEAD_SEGMENT)).value
    completed = "https://schema.org/CompletedActionStatus"
    failed = "https://schema.org/FailedActionStatus"
    assert _rows(DMW_TOOLS_CALLED_BY_EACH_STEP, run_provenance_quads(_run(), IRIS)) == {
        (STEP_RUN, "read_source_text", completed, "2026-10-19T09:30:20.123Z", segment),
        (STEP_RUN, "read_process_item", failed, "resource_not_found", "2026-10-19T09:30:24.123Z"),
    }


BUILTIN_TOOL_OF_EACH_TOOL_STEP: Final = """
SELECT ?stepRun ?tool ?serverVersion WHERE {
  ?stepRun dcterms:type dmwt:StepRun ;
           prov:used ?tool ;
           dmwt:serverVersion ?serverVersion .
  ?tool a dmwp:BuiltInTool .
}
"""
"""Gap 2 (G2b): which built-in tool version a tool step ran, with the server version."""


def test_a_tool_step_names_the_built_in_tool_and_server_version_it_ran_with() -> None:
    builtin = IRIS.builtin_tool("check_instance_data", 1).value
    assert _rows(BUILTIN_TOOL_OF_EACH_TOOL_STEP, run_provenance_quads(_run(), IRIS)) == {
        (CHECK_STEP_RUN, builtin, "0.9.2")
    }


APPROVALS_BEFORE_STEP_RUN_BY_SERVER_CLOCK: Final = """
SELECT ?stepRun ?version ?approvedBeforeStep WHERE {
  ?stepRun dcterms:type dmwt:StepRun ; prov:startedAtTime ?stepStart .
  { ?stepRun prov:used ?version } UNION { ?stepRun prov:used/prov:wasDerivedFrom ?version }
  ?approval a dmwp:Approval ;
            dcterms:type dmwt:Approval ;
            dmwp:coversVersion ?version ;
            prov:endedAtTime ?approvedAt .
  BIND (?approvedAt < ?stepStart AS ?approvedBeforeStep)
}
"""
"""Gap 6 (G6): whether every approval covering a version ended before the step run that
used it started, on one clock (the server's)."""


def test_every_covering_approval_ended_before_the_step_run_started_by_the_server_clock() -> None:
    quads = [*run_provenance_quads(_run(), IRIS), *merge_provenance_quads(_merge(), IRIS)]
    assert _rows(APPROVALS_BEFORE_STEP_RUN_BY_SERVER_CLOCK, quads) == {
        (STEP_RUN, _version(fictional.PROMPT), "true"),
        (STEP_RUN, _version(GUIDELINE), "true"),
    }


ACCEPTANCE_BEFORE_RELEASE: Final = """
SELECT DISTINCT ?result ?curator ?acceptedAfterRunStart WHERE {
  ?acceptance a dmwp:Acceptance ; dcterms:type dmwt:Acceptance ;
              prov:used ?result ; prov:endedAtTime ?at ;
              prov:qualifiedAssociation ?association .
  ?association prov:agent ?curator ; prov:hadRole dmwt:CuratorRole .
  ?result prov:wasGeneratedBy/dcterms:isPartOf/dcterms:isPartOf ?run .
  ?run dcterms:type dmwt:Run ; prov:startedAtTime ?start .
  BIND (?at > ?start AS ?acceptedAfterRunStart)
}
"""
"""Gap 7 (G7, same pattern as statement-audit A9): who accepted a result and whether that
came after the run started, from the standalone acceptance graph before any release."""


def test_an_acceptance_answers_a9_before_any_dataset_release() -> None:
    facts = fictional.agent_facts(output_entry=5)
    assert facts.generation.kind == "agent_turn"
    aligned = facts.model_copy(
        update={
            "generation": facts.generation.model_copy(
                update={"request_entry": 4, "step_key": "extract"}
            )
        }
    )
    decision = CurationDecision(
        decision_id=str(CurationDecisionId.generate()),
        extraction=f"{fictional.THREAD}#5",
        kind=CurationDecisionKind.ACCEPT,
        curator=fictional.REVIEWER,
        comment="",
        at=fictional.AT + timedelta(minutes=5),
    )
    quads = [
        *run_provenance_quads(_run(), IRIS),
        *provenance_quads(aligned, IRIS),
        *acceptance_quads(decision, IRIS),
    ]
    result = IRIS.extraction(ThreadEntryRef(THREAD, 5)).value
    curator = IRIS.user(UserId.parse(fictional.REVIEWER)).value
    assert _rows(ACCEPTANCE_BEFORE_RELEASE, quads) == {(result, curator, "true")}


RESULTS_AND_THEIR_UPSTREAM_STEPS: Final = """
SELECT DISTINCT ?result ?stepRun WHERE {
  ?result a dmwp:ExtractedStatements ;
          prov:wasDerivedFrom*/prov:wasGeneratedBy/dcterms:isPartOf? ?stepRun .
  ?stepRun pplan:correspondsToStep ?step .
}
"""
"""Gap 8 (G8): a portable audit finds each extraction result by `dmwp:ExtractedStatements` and
reaches both the producing step run and every upstream step run through `prov:wasDerivedFrom*`
from the computed run graph alone, touching no stored digest."""


def test_a_portable_audit_finds_extraction_results_and_upstream_steps_in_the_run_graph() -> None:
    context_req = ThreadEntryRef(THREAD, 2)
    extract_req = ThreadEntryRef(THREAD, 4)
    context_step = StepRunFacts(
        kind="tool",
        step_key="context",
        request=str(context_req),
        result=f"{fictional.THREAD}#3",
        outcome="completed",
        placement=RecordedPlacement(workflow=fictional.WORKFLOW, key="context"),
        step=fictional.REVIEW_STEP,
        versions_used=(),
        builtin_tool="builtin:read_context@1",
        content_version=_content("3"),
        used=(
            UsedValue(input="text", entry=None, references_read=(HEAD_SEGMENT,), source="selector"),
        ),
        generated=(GeneratedValue(entry=f"{fictional.THREAD}#20", part="context"),),
        host=fictional.HOST,
        requested_at=fictional.AT,
        ended_at=fictional.AT + timedelta(seconds=2),
    )
    extract_step = StepRunFacts(
        kind="agent",
        step_key="extract",
        request=str(extract_req),
        result=f"{fictional.THREAD}#6",
        outcome="completed",
        placement=RecordedPlacement(workflow=fictional.WORKFLOW, key="extract"),
        step=fictional.STEP,
        versions_used=(fictional.PROMPT,),
        content_version=_content("3"),
        used=(UsedValue(input="context", entry=f"{fictional.THREAD}#20"),),
        generated=(
            GeneratedValue(entry=f"{fictional.THREAD}#5", part="result", extraction_result=True),
        ),
        host=fictional.HOST,
        requested_at=fictional.AT + timedelta(seconds=3),
        ended_at=fictional.AT + timedelta(seconds=10),
    )
    chained = RunFacts(
        project_id=fictional.PROJECT,
        thread_id=fictional.THREAD,
        host=fictional.HOST,
        started_by=fictional.HOST,
        started_at=fictional.AT,
        workflow=fictional.WORKFLOW,
        step_runs=(context_step, extract_step),
    )
    prefix = "PREFIX pplan: <http://purl.org/net/p-plan#>\n"
    result = IRIS.extraction(ThreadEntryRef(THREAD, 5)).value
    assert _rows(
        prefix + RESULTS_AND_THEIR_UPSTREAM_STEPS, run_provenance_quads(chained, IRIS)
    ) == {
        (result, IRIS.step_run(context_req, "context").value),
        (result, IRIS.step_run(extract_req, "extract").value),
    }
