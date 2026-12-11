"""The provenance of a run (K-3, extended; built provisionally, awaiting acceptance): every
step run is plain PROV-O and P-Plan of the process, the lineage between steps joins at the
entries DMW already issues, the LLM that ran is a fact of its own, tool calls name only the
tool, status, server start time and IDs read, and every IRI DMW writes there resolves.
Fictional facts only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

import pyoxigraph
import pytest

from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.public.process import DMWP
from dmw.data import (
    ACCEPTANCE_MAPPING,
    RUN_PROVENANCE_MAPPING,
    CurationDecision,
    CurationDecisionId,
    CurationDecisionKind,
    GeneratedValue,
    KnowledgeIris,
    RecordedAgent,
    RecordedFile,
    RecordedPlacement,
    RecordedRoute,
    RecordedToolCall,
    RunFacts,
    StepRunFacts,
    UsedValue,
    acceptance_quads,
    run_provenance_quads,
)
from dmw.data.knowledge.graphs.packages import acceptance_triples
from dmw.kernel.dmw_terms import (
    DMW_TERMS_TURTLE,
    DMWT_NAMESPACE,
    PROVENANCE_MAPPING,
    RUN,
    SERVER_VERSION,
    STEP_RUN,
    TOOL_CALL,
    USED_LLM,
    ProvenanceRole,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import CollectionId, ThreadId, UserId
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import (
    DCTERMS,
    OA,
    P_PLAN,
    PROV,
    RDF_TYPE,
    SCHEMA,
    date_time_literal,
)
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef, VersionRef
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from dmw.kernel.rdf import Quad, Term

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
THREAD: Final = ThreadId.parse(fictional.THREAD)
TOOL: Final = f"{fictional.STEP.split('@')[0]}@{'9' * 40}"


def _entry(number: int) -> str:
    return f"{fictional.THREAD}#{number}"


def _run() -> RunFacts:
    """Align, then reslice the warp align made, then an agent that describes the result."""
    placement = RecordedPlacement(workflow=fictional.WORKFLOW, key="align")
    align = StepRunFacts(
        kind="tool",
        step_key="align",
        request=_entry(2),
        result=_entry(4),
        outcome="completed",
        placement=placement,
        step=fictional.STEP,
        versions_used=(TOOL, fictional.WORKFLOW),
        builtin_tool="builtin:fictional_convert@1",
        server_version="0.9.2",
        used=(
            UsedValue(
                input="image",
                entry=None,
                file=RecordedFile(
                    path="anatomy1.img", sha256="a" * 64, size_bytes=3, metadata={"center": "0 0 0"}
                ),
            ),
        ),
        generated=(
            GeneratedValue(entry=_entry(3), part="warp", file=RecordedFile(path="warp1.warp")),
            # A header the step read out of its own input: it describes that input.
            GeneratedValue(
                entry=_entry(11),
                part="header",
                file=RecordedFile(path="anatomy1.img", metadata={"global maximum": "4095"}),
            ),
        ),
        connector_id=fictional.CONNECTOR,
        host=fictional.HOST,
        requested_at=fictional.AT,
        ended_at=fictional.AT + timedelta(minutes=2),
    )
    reslice = align.model_copy(
        update={
            "step_key": "reslice",
            "request": _entry(5),
            "result": _entry(7),
            "placement": RecordedPlacement(workflow=fictional.WORKFLOW, key="reslice"),
            "used": (UsedValue(input="warp", entry=_entry(3)),),
            "generated": (GeneratedValue(entry=_entry(6), part="image"),),
        }
    )
    describe = StepRunFacts(
        kind="agent",
        step_key="describe",
        request=_entry(8),
        result=_entry(10),
        outcome="completed",
        placement=RecordedPlacement(workflow=fictional.WORKFLOW, key="describe"),
        step=fictional.REVIEW_STEP,
        versions_used=(fictional.PROMPT,),
        used=(UsedValue(input="image", entry=_entry(6)),),
        generated=(GeneratedValue(entry=_entry(9), part="result", extraction_result=True),),
        tool_calls=(
            RecordedToolCall(
                entry=_entry(12),
                tool="read_source_text",
                outcome="ok",
                started_at=fictional.AT + timedelta(seconds=10),
                references_read=(f"{fictional.DOCUMENT}#head",),
            ),
            RecordedToolCall(
                entry=_entry(13),
                tool="read_process_item",
                outcome="resource_not_found",
                started_at=fictional.AT + timedelta(seconds=20),
                references_read=(),
            ),
        ),
        server_version="0.9.2",
        route=RecordedRoute(kind="agent", name="fictional-agent", requested_model=None),
        ran=RecordedAgent(name="Fictional agent", version="1.0", model="fictional-llm-2"),
        connector_id=fictional.CONNECTOR,
        host=fictional.HOST,
        requested_at=fictional.AT,
        ended_at=fictional.AT + timedelta(minutes=1),
    )
    return RunFacts(
        project_id=fictional.PROJECT,
        thread_id=fictional.THREAD,
        host=fictional.HOST,
        started_by=fictional.HOST,
        started_at=fictional.AT,
        workflow=fictional.WORKFLOW,
        step_runs=(align, reslice, describe),
    )


def _objects(quads: list[Quad], subject: Term, predicate: Iri) -> set[Term]:
    return {q.object for q in quads if q.subject == subject and q.predicate == predicate}


def _step_run(key: str, entry: int) -> Iri:
    return IRIS.step_run(ThreadEntryRef(THREAD, entry), key)


def test_the_lineage_of_a_file_joins_at_the_entry_that_records_it() -> None:
    quads = run_provenance_quads(_run(), IRIS)
    warp = IRIS.thread_entry(ThreadEntryRef(THREAD, 3))
    assert _objects(quads, warp, PROV["wasGeneratedBy"]) == {_step_run("align", 2)}
    assert warp in _objects(quads, _step_run("reslice", 5), PROV["used"])
    assert _objects(quads, warp, Iri("https://schema.org/name")) == {Literal("warp1.warp")}
    # A file the host's workspace gave is the run's input, with its path and digest.
    given = IRIS.step_run_input(ThreadEntryRef(THREAD, 2), "align", "image")
    assert given in _objects(quads, _step_run("align", 2), PROV["used"])
    assert _objects(quads, given, Iri("https://schema.org/sha256")) == {Literal("a" * 64)}


def _annotation(quads: list[Quad], value: Iri, key: str) -> tuple[set[Term], set[Term]]:
    """What one key's annotation stated with `value` targets, and who generated it."""
    annotation = value.child("metadata", quote(key, safe=""))
    return (
        _objects(quads, annotation, OA["hasTarget"]),
        _objects(quads, annotation, PROV["wasGeneratedBy"]),
    )


def test_file_metadata_is_annotated_by_whoever_stated_it() -> None:
    """A start's metadata on a file the run was given is stated by the run; a step's output of
    the same path as one of its inputs describes that input, stated by the step run."""
    quads = run_provenance_quads(_run(), IRIS)
    given = IRIS.step_run_input(ThreadEntryRef(THREAD, 2), "align", "image")
    assert _annotation(quads, given, "center") == ({given}, {IRIS.thread(THREAD)})
    header = IRIS.thread_entry(ThreadEntryRef(THREAD, 11))
    assert _annotation(quads, header, "global maximum") == ({given}, {_step_run("align", 2)})


def test_each_step_run_is_part_of_the_run_and_follows_the_workflow_version() -> None:
    """P-Plan's reading (review B7): the plan is the Workflow version whose step the activity
    corresponds to; the step definition it ran is DMW's own relation."""
    quads = run_provenance_quads(_run(), IRIS)
    run = IRIS.thread(THREAD)
    workflow = IRIS.item_version(VersionRef.parse(fictional.WORKFLOW))
    assert _objects(quads, run, DCTERMS["type"]) == {RUN}
    for key, entry in (("align", 2), ("reslice", 5), ("describe", 8)):
        activity = _step_run(key, entry)
        assert _objects(quads, activity, DCTERMS["type"]) == {STEP_RUN}
        assert _objects(quads, activity, DCTERMS["isPartOf"]) == {run}
        assert _objects(quads, activity, P_PLAN["correspondsToStep"]) == {
            IRIS.workflow_step(VersionRef.parse(fictional.WORKFLOW), key)
        }
        plans = {
            plan
            for association in _objects(quads, activity, PROV["qualifiedAssociation"])
            for plan in _objects(quads, association, PROV["hadPlan"])
        }
        assert plans == {workflow}
    align = _step_run("align", 2)
    step = IRIS.item_version(VersionRef.parse(fictional.STEP))
    assert _objects(quads, align, DMWP.term("ranDefinition")) == {step}
    assert IRIS.item_version(VersionRef.parse(TOOL)) in _objects(quads, align, PROV["used"])


def _hosts(quads: list[Quad], activity: Iri) -> set[Term]:
    return {
        agent
        for association in _objects(quads, activity, PROV["qualifiedAssociation"])
        if ProvenanceRole.HOST.iri in _objects(quads, association, PROV["hadRole"])
        for agent in _objects(quads, association, PROV["agent"])
    }


def test_a_step_run_ran_for_the_host_at_its_request() -> None:
    """Review P1 (9 Dec): a hand-off changes the host of the step runs after it, not before;
    the run names everyone who hosted it."""
    run = _run()
    align, reslice, describe = run.step_runs
    handed_off = run.model_copy(
        update={
            "step_runs": (
                align,
                reslice.model_copy(update={"host": fictional.REVIEWER}),
                describe.model_copy(update={"host": fictional.REVIEWER}),
            )
        }
    )
    quads = run_provenance_quads(handed_off, IRIS)
    first, second = (IRIS.user(UserId.parse(user)) for user in (fictional.HOST, fictional.REVIEWER))
    assert _hosts(quads, _step_run("align", 2)) == {first}
    assert _hosts(quads, _step_run("reslice", 5)) == {second}
    assert _hosts(quads, IRIS.thread(THREAD)) == {first, second}
    # The software agent of the later agent step acts for the later host.
    describe_agents = {
        agent
        for association in _objects(quads, _step_run("describe", 8), PROV["qualifiedAssociation"])
        if ProvenanceRole.AGENT.iri in _objects(quads, association, PROV["hadRole"])
        for agent in _objects(quads, association, PROV["agent"])
    }
    assert {
        principal
        for agent in describe_agents
        for principal in _objects(quads, agent, PROV["actedOnBehalfOf"])
    } == {second}


def test_an_agent_step_run_states_the_llm_that_actually_ran() -> None:
    """Review B3: the LLM is a triple, not only a segment of the software agent's IRI."""
    quads = run_provenance_quads(_run(), IRIS)
    assert _objects(quads, _step_run("describe", 8), USED_LLM) == {Literal("fictional-llm-2")}
    assert _objects(quads, _step_run("align", 2), USED_LLM) == set()


def test_tool_calls_builtin_tool_server_version_and_server_clock_are_written() -> None:
    """Mapping @5 (gaps 2 and 6): server clock times on step runs, tool call activities with
    names and IDs only, built-in tools typed dmwp:BuiltInTool, and dmwt:serverVersion."""
    quads = run_provenance_quads(_run(), IRIS)
    describe = _step_run("describe", 8)
    align = _step_run("align", 2)
    assert _objects(quads, describe, PROV["startedAtTime"]) == {date_time_literal(fictional.AT)}
    assert _objects(quads, describe, PROV["endedAtTime"]) == {
        date_time_literal(fictional.AT + timedelta(minutes=1))
    }
    assert _objects(quads, describe, SERVER_VERSION) == {Literal("0.9.2")}
    assert _objects(quads, align, SERVER_VERSION) == {Literal("0.9.2")}
    builtin = IRIS.builtin_tool("fictional_convert", 1)
    assert builtin in _objects(quads, align, PROV["used"])
    assert DMWP.term("BuiltInTool") in _objects(quads, builtin, RDF_TYPE)

    ok_call = IRIS.tool_call(ThreadEntryRef(THREAD, 12))
    assert _objects(quads, ok_call, DCTERMS["type"]) == {TOOL_CALL}
    assert _objects(quads, ok_call, DCTERMS["isPartOf"]) == {describe}
    assert _objects(quads, ok_call, DCTERMS["source"]) == {
        IRIS.thread_entry(ThreadEntryRef(THREAD, 12))
    }
    assert _objects(quads, ok_call, SCHEMA["name"]) == {Literal("read_source_text")}
    assert _objects(quads, ok_call, SCHEMA["actionStatus"]) == {SCHEMA["CompletedActionStatus"]}
    assert _objects(quads, ok_call, SCHEMA["error"]) == set()
    assert _objects(quads, ok_call, PROV["startedAtTime"]) == {
        date_time_literal(fictional.AT + timedelta(seconds=10))
    }

    failed_call = IRIS.tool_call(ThreadEntryRef(THREAD, 13))
    assert _objects(quads, failed_call, SCHEMA["actionStatus"]) == {SCHEMA["FailedActionStatus"]}
    assert _objects(quads, failed_call, SCHEMA["error"]) == {Literal("resource_not_found")}
    assert _objects(quads, failed_call, PROV["used"]) == set()


def test_the_run_graph_is_named_and_versioned_apart_from_extraction_results() -> None:
    """Review B6: an extraction result's stored graph never changes; this graph carries its
    own mapping version."""
    run_graph = IRIS.run_provenance_graph(THREAD)
    quads = run_provenance_quads(_run(), IRIS)
    assert {quad.graph for quad in quads} == {run_graph}
    assert _objects(quads, run_graph, PROVENANCE_MAPPING) == {Literal(RUN_PROVENANCE_MAPPING)}


def test_a_collection_bound_outside_step_requests_gets_no_false_version_of() -> None:
    """PG2: when a step's request names no corpus_version, a corpus version read by a tool
    call whose collection is in RunFacts.collections is written as a collection version,
    never as an item version with a false dmwp:versionOf."""
    corpus = CollectionId.generate()
    corpus_version = f"{corpus}@{'e' * 40}"
    base = _run()
    align, reslice, describe = base.step_runs
    call = RecordedToolCall(
        entry=_entry(14),
        tool="search_corpus",
        outcome="ok",
        started_at=fictional.AT + timedelta(seconds=25),
        references_read=(corpus_version,),
    )
    run = base.model_copy(
        update={
            "collections": (str(corpus),),
            "step_runs": (
                align,
                reslice,
                describe.model_copy(
                    update={
                        "corpus_version": None,
                        "versions_used": (*describe.versions_used, corpus_version),
                        "tool_calls": (*describe.tool_calls, call),
                    }
                ),
            ),
        }
    )

    quads = run_provenance_quads(run, IRIS)

    expected = IRIS.collection_version(CollectionVersionRef.parse(corpus_version))
    false_item = IRIS.item_version(VersionRef.parse(corpus_version))
    assert expected in _objects(quads, _step_run("describe", 8), PROV["used"])
    assert expected in _objects(quads, IRIS.tool_call(ThreadEntryRef(THREAD, 14)), PROV["used"])
    assert all(false_item not in (q.subject, q.object) for q in quads)
    assert _objects(quads, false_item, DMWP.term("versionOf")) == set()


def test_acceptance_quads_reuses_acceptance_triples_and_refuses_rejections() -> None:
    """Gap 7 + council C1: a curator's acceptance has a standalone provenance graph before any
    dataset release, adding `rdf:type dmwp:Acceptance` beside `acceptance_triples` while leaving
    `acceptance_triples` unchanged for frozen releases and trusty URIs; rejections are refused."""
    decision_id = CurationDecisionId.generate()
    decision = CurationDecision(
        decision_id=str(decision_id),
        extraction=_entry(9),
        kind=CurationDecisionKind.ACCEPT,
        curator=fictional.REVIEWER,
        comment="",
        at=fictional.AT + timedelta(minutes=5),
    )
    quads = acceptance_quads(decision, IRIS)
    graph = IRIS.acceptance_provenance_graph(decision_id)
    activity = IRIS.curation_decision(decision_id)
    base_triples = set(acceptance_triples(decision, IRIS))
    assert (activity, RDF_TYPE, DMWP.term("Acceptance")) not in base_triples
    assert {quad.graph for quad in quads} == {graph}
    assert _objects(quads, graph, PROVENANCE_MAPPING) == {Literal(ACCEPTANCE_MAPPING)}
    assert {(q.subject, q.predicate, q.object) for q in quads if q.subject != graph} == (
        base_triples | {(activity, RDF_TYPE, DMWP.term("Acceptance"))}
    )

    rejection = decision.model_copy(
        update={"kind": CurationDecisionKind.REJECT, "comment": "Fictional defect."}
    )
    with pytest.raises(DmwError) as rejected:
        acceptance_quads(rejection, IRIS)
    assert rejected.value.code is ErrorCode.INVALID_VALUE


def test_generated_outputs_derive_from_used_inputs_and_type_extraction_results() -> None:
    """Gap 8: each generated output is `prov:wasDerivedFrom` the step run's used values, and
    an output flagged `extraction_result` types its extraction IRI as `dmwp:ExtractedStatements`
    derived from that output entry (touching no stored digest)."""
    quads = run_provenance_quads(_run(), IRIS)
    given = IRIS.step_run_input(ThreadEntryRef(THREAD, 2), "align", "image")
    warp = IRIS.thread_entry(ThreadEntryRef(THREAD, 3))
    image = IRIS.thread_entry(ThreadEntryRef(THREAD, 6))
    result_entry = IRIS.thread_entry(ThreadEntryRef(THREAD, 9))
    extraction = IRIS.extraction(ThreadEntryRef(THREAD, 9))

    assert _objects(quads, warp, PROV["wasDerivedFrom"]) == {given}
    assert _objects(quads, image, PROV["wasDerivedFrom"]) == {warp}
    assert _objects(quads, result_entry, PROV["wasDerivedFrom"]) == {image}
    assert DMWP.term("ExtractedStatements") in _objects(quads, extraction, RDF_TYPE)
    assert _objects(quads, extraction, PROV["wasDerivedFrom"]) == {result_entry}
    # Non-extraction outputs get no ExtractedStatements typing.
    assert _objects(quads, IRIS.extraction(ThreadEntryRef(THREAD, 3)), RDF_TYPE) == set()


def test_every_term_is_declared_and_every_iri_under_the_base_resolves() -> None:
    declared = {
        quad.subject.value
        for quad in pyoxigraph.parse(DMW_TERMS_TURTLE, pyoxigraph.RdfFormat.TURTLE)
        if isinstance(quad.subject, pyoxigraph.NamedNode)
    }
    decision = CurationDecision(
        decision_id=str(CurationDecisionId.generate()),
        extraction=_entry(9),
        kind=CurationDecisionKind.ACCEPT,
        curator=fictional.REVIEWER,
        comment="",
        at=fictional.AT + timedelta(minutes=5),
    )
    quads = [*run_provenance_quads(_run(), IRIS), *acceptance_quads(decision, IRIS)]
    iris = {
        term.value
        for quad in quads
        for term in (quad.subject, quad.predicate, quad.object, quad.graph)
        if isinstance(term, Iri)
    }
    assert {iri for iri in iris if iri.startswith(DMWT_NAMESPACE)} <= declared
    own = {iri.removeprefix(PROCESS_NAMESPACE) for iri in iris if iri.startswith(PROCESS_NAMESPACE)}
    assert own <= DMWP.declared
    base = f"{IRIS.base.value}/"
    for iri in iris:
        if iri.startswith(base):
            IRIS.resolve(iri.removeprefix(base))  # raises for an IRI DMW does not issue
