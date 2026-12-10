"""The provenance of a run and of a merge (K-3, extended; built provisionally, awaiting
acceptance): every step run is plain PROV-O and P-Plan of the process, the lineage between
steps joins at the entries DMW already issues, the LLM that ran is a fact of its own, a merge
names what it replaced and made with the outcome of each check of the merged head and who
approved that head, and every IRI DMW writes there resolves. Fictional facts only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final
from urllib.parse import quote

import pyoxigraph

from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.public.process import DMWP
from dmw.content.public.project import CHECK_OUTCOMES, CheckRunId
from dmw.content.public.reviews import ReviewDecisionId
from dmw.data import (
    RUN_PROVENANCE_MAPPING,
    GeneratedValue,
    KnowledgeIris,
    MergeFacts,
    RecordedAgent,
    RecordedApproval,
    RecordedCheckResult,
    RecordedCheckRun,
    RecordedFile,
    RecordedPlacement,
    RecordedRoute,
    RunFacts,
    StepRunFacts,
    UsedValue,
    merge_provenance_quads,
    run_provenance_quads,
)
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.dmw_terms import (
    DMW_TERMS_TURTLE,
    DMWT_NAMESPACE,
    MERGE,
    PROVENANCE_MAPPING,
    RUN,
    STEP_RUN,
    USED_LLM,
    ProvenanceRole,
)
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, ThreadId, UserId
from dmw.kernel.rdf import Iri, Literal, canonical_n_quads
from dmw.kernel.rdf_vocabularies import DCTERMS, OA, P_PLAN, PROV
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, ThreadEntryRef, VersionRef
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from dmw.kernel.rdf import Quad, Term

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
THREAD: Final = ThreadId.parse(fictional.THREAD)
TOOL: Final = f"{fictional.STEP.split('@')[0]}@{'9' * 40}"
COLLECTION: Final = CollectionId.generate()
CHANGE_SET: Final = str(ChangeSetId.generate())
CHECK_RUN: Final = str(CheckRunId.generate())
APPROVER: Final = str(UserId.generate())
APPROVALS: Final = (str(ReviewDecisionId.generate()), str(ReviewDecisionId.generate()))
CHANGED: Final = {
    kind: f"{ItemId.generate()}@{'4' * 40}" for kind in ("prompt", "tool", "workflow")
}
"""The merged change set's item versions at its head: an approval covers the tool, the merging
curator's own earlier approval the prompt, and only the merge itself covers the Workflow."""
STATUSES: Final = (
    CheckStatus.PASSED,
    CheckStatus.FAILED,
    CheckStatus.CANNOT_RUN,
    CheckStatus.NOT_CHECKED,
)


def _entry(number: int) -> str:
    return f"{fictional.THREAD}#{number}"


def _version(commit: str) -> str:
    return str(CollectionVersionRef(COLLECTION, GitObjectId(commit * 40)))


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
        generated=(GeneratedValue(entry=_entry(9), part="result"),),
        route=RecordedRoute(kind="agent", name="fictional-agent", requested_model=None),
        ran=RecordedAgent(name="Fictional agent", version="1.0", model="fictional-llm-2"),
        connector_id=fictional.CONNECTOR,
        host=fictional.HOST,
        requested_at=fictional.AT,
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


def _merge() -> MergeFacts:
    return MergeFacts(
        project_id=fictional.PROJECT,
        change_set_id=CHANGE_SET,
        base=_version("1"),
        head=_version("2"),
        merged=_version("3"),
        curator=fictional.REVIEWER,
        merged_at=fictional.AT,
        approvals=(
            RecordedApproval(
                approval_id=APPROVALS[0],
                curator=APPROVER,
                approved_at=fictional.AT - timedelta(hours=1),
                covered=(CHANGED["tool"],),
            ),
            RecordedApproval(
                approval_id=APPROVALS[1],
                curator=fictional.REVIEWER,
                approved_at=fictional.AT - timedelta(minutes=10),
                covered=(CHANGED["prompt"],),
            ),
        ),
        merge_covered=tuple(sorted((CHANGED["prompt"], CHANGED["workflow"]))),
        check_runs=(
            RecordedCheckRun(
                check_run_id=CHECK_RUN,
                checked=_version("2"),
                ran_at=fictional.AT,
                status=CheckStatus.FAILED,
                results=tuple(
                    RecordedCheckResult(check_id=f"check-{n}", kind=CheckKind.SHAPES, status=status)
                    for n, status in enumerate(STATUSES, 1)
                ),
            ),
        ),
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


def test_the_graphs_are_named_and_versioned_apart_from_extraction_results() -> None:
    """Review B6: an extraction result's stored graph never changes; these graphs carry their
    own mapping version."""
    run_graph = IRIS.run_provenance_graph(THREAD)
    merge_graph = IRIS.merge_provenance_graph(ChangeSetId.parse(CHANGE_SET))
    for quads, graph in (
        (run_provenance_quads(_run(), IRIS), run_graph),
        (merge_provenance_quads(_merge(), IRIS), merge_graph),
    ):
        assert {quad.graph for quad in quads} == {graph}
        assert _objects(quads, graph, PROVENANCE_MAPPING) == {Literal(RUN_PROVENANCE_MAPPING)}


def test_a_merge_names_what_it_replaced_and_made_and_each_check_outcome() -> None:
    quads = merge_provenance_quads(_merge(), IRIS)
    change_set = ChangeSetId.parse(CHANGE_SET)
    merge = IRIS.merge(change_set)
    base, head, merged = (
        IRIS.collection_version(CollectionVersionRef.parse(_version(c))) for c in "123"
    )
    report = IRIS.check_report(CHECK_RUN)
    assert _objects(quads, merge, DCTERMS["type"]) == {MERGE}
    assert _objects(quads, merge, PROV["used"]) == {IRIS.change_set(change_set), base, head, report}
    assert _objects(quads, merged, PROV["wasGeneratedBy"]) == {merge}
    curator = IRIS.user(UserId.parse(fictional.REVIEWER))
    association = IRIS.association(merge, ProvenanceRole.CURATOR, curator)
    assert _objects(quads, association, PROV["hadRole"]) == {ProvenanceRole.CURATOR.iri}
    assert _objects(quads, IRIS.check_run(CHECK_RUN), PROV["used"]) == {head}
    assert _objects(quads, report, DMWP.term("checkOutcome")) == {
        CHECK_OUTCOMES[CheckStatus.FAILED]
    }
    outcomes = [
        _objects(quads, IRIS.check_result(CHECK_RUN, n), DMWP.term("checkOutcome"))
        for n in range(1, 5)
    ]
    assert outcomes == [{CHECK_OUTCOMES[status]} for status in STATUSES]


WHO_APPROVED_THE_MERGED_VERSION: Final = """
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX dmwt: <https://w3id.org/hisqu/dmw/terms#>
PREFIX prov: <http://www.w3.org/ns/prov#>
SELECT ?head ?curator WHERE {
  ?merge dcterms:type dmwt:Merge ; prov:generated ?merged ;
         prov:used ?head ; prov:wasInformedBy ?approval .
  ?approval dcterms:type dmwt:Approval ; prov:used ?head ; prov:endedAtTime ?approvedAt ;
            prov:qualifiedAssociation ?association .
  ?association prov:hadRole dmwt:CuratorRole ; prov:agent ?curator .
}
ORDER BY ?approvedAt
"""
"""The reader's question (docs/components/knowledge-data.md, K-3): who approved the version
that was merged, in the order they did."""


def test_who_approved_the_merged_version_is_one_query_over_the_merge_graph() -> None:
    """Every approval that let the change set merge is stated, each tied to the head it
    approved, not only the curator who merged."""
    head = IRIS.collection_version(CollectionVersionRef.parse(_version("2"))).value
    curators = (APPROVER, fictional.REVIEWER)
    assert _merge_graph_rows(WHO_APPROVED_THE_MERGED_VERSION) == [
        (head, IRIS.user(UserId.parse(curator)).value) for curator in curators
    ]


WHO_COVERED_EACH_CHANGED_ITEM: Final = """
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX dmwt: <https://w3id.org/hisqu/dmw/terms#>
PREFIX prov: <http://www.w3.org/ns/prov#>
SELECT ?item ?coveredBy ?separately WHERE {
  ?merge dcterms:type dmwt:Merge .
  {
    ?merge prov:wasInformedBy ?approval .
    ?approval dmwt:coversVersion ?item ; prov:qualifiedAssociation/prov:agent ?coveredBy .
    BIND (true AS ?separately)
  } UNION {
    ?merge dmwt:coversVersion ?item ; prov:qualifiedAssociation/prov:agent ?coveredBy .
    BIND (false AS ?separately)
  }
}
"""
"""Review gap F2 (10 Dec): which curator's decision covered each changed item version, and
whether that was an approval of its own or the merge itself (R-2)."""


def test_each_changed_item_is_covered_by_the_decisions_that_recorded_it() -> None:
    """An approval of the merged head covers only the item versions its decision recorded,
    and the merge's own coverage is stated apart from any separate approval."""
    tool, prompt, workflow = (
        IRIS.item_version(VersionRef.parse(CHANGED[kind])).value
        for kind in ("tool", "prompt", "workflow")
    )
    approver, reviewer = (IRIS.user(UserId.parse(u)).value for u in (APPROVER, fictional.REVIEWER))
    assert set(_merge_graph_rows(WHO_COVERED_EACH_CHANGED_ITEM)) == {
        (tool, approver, "true"),
        (prompt, reviewer, "true"),
        (prompt, reviewer, "false"),
        (workflow, reviewer, "false"),
    }


def _merge_graph_rows(query: str) -> list[tuple[str, ...]]:
    store = pyoxigraph.Store()
    quads = merge_provenance_quads(_merge(), IRIS)
    store.load(canonical_n_quads(quads), pyoxigraph.RdfFormat.N_QUADS)
    solutions = store.query(query, use_default_graph_as_union=True)
    assert isinstance(solutions, pyoxigraph.QuerySolutions)
    return [tuple(term.value for term in solution if term is not None) for solution in solutions]


def test_every_term_is_declared_and_every_iri_under_the_base_resolves() -> None:
    declared = {
        quad.subject.value
        for quad in pyoxigraph.parse(DMW_TERMS_TURTLE, pyoxigraph.RdfFormat.TURTLE)
        if isinstance(quad.subject, pyoxigraph.NamedNode)
    }
    quads = [*run_provenance_quads(_run(), IRIS), *merge_provenance_quads(_merge(), IRIS)]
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
