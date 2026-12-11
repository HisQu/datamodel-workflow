"""The provenance of a merge (K-3, extended; built provisionally, awaiting acceptance): a
merge names what it replaced and made with the outcome of each check of the merged head, who
approved that head, which curator covered each changed item, and every IRI DMW writes there
resolves. Fictional facts only."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

import pyoxigraph

from dmw.content.process.graph.vocabulary import PROCESS_NAMESPACE
from dmw.content.public.process import DMWP
from dmw.content.public.project import CHECK_OUTCOMES, CheckRunId
from dmw.content.public.reviews import ReviewDecisionId
from dmw.data import (
    RUN_PROVENANCE_MAPPING,
    KnowledgeIris,
    MergeFacts,
    RecordedApproval,
    RecordedCheckResult,
    RecordedCheckRun,
    merge_provenance_quads,
)
from dmw.kernel.checks import CheckKind, CheckStatus
from dmw.kernel.dmw_terms import (
    APPROVAL,
    DMW_TERMS_TURTLE,
    DMWT_NAMESPACE,
    MERGE,
    PROVENANCE_MAPPING,
    ProvenanceRole,
)
from dmw.kernel.ids import ChangeSetId, CollectionId, ItemId, UserId
from dmw.kernel.rdf import Iri, Literal, canonical_n_quads
from dmw.kernel.rdf_vocabularies import DCTERMS, PROV, RDF_TYPE
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from dmw.kernel.rdf import Quad, Term

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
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


def _version(commit: str) -> str:
    return str(CollectionVersionRef(COLLECTION, GitObjectId(commit * 40)))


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


def test_the_merge_graph_is_named_and_versioned_apart_from_extraction_results() -> None:
    """Review B6: an extraction result's stored graph never changes; the merge graph carries
    its own mapping version."""
    merge_graph = IRIS.merge_provenance_graph(ChangeSetId.parse(CHANGE_SET))
    quads = merge_provenance_quads(_merge(), IRIS)
    assert {quad.graph for quad in quads} == {merge_graph}
    assert _objects(quads, merge_graph, PROVENANCE_MAPPING) == {Literal(RUN_PROVENANCE_MAPPING)}


def test_a_merge_names_what_it_replaced_and_made_and_each_check_outcome() -> None:
    quads = merge_provenance_quads(_merge(), IRIS)
    change_set = ChangeSetId.parse(CHANGE_SET)
    merge = IRIS.merge(change_set)
    base, head, merged = (
        IRIS.collection_version(CollectionVersionRef.parse(_version(c))) for c in "123"
    )
    report = IRIS.check_report(CHECK_RUN)
    assert _objects(quads, merge, RDF_TYPE) == {PROV["Activity"], DMWP.term("Merge")}
    assert _objects(quads, merge, DCTERMS["type"]) == {MERGE}
    for approval_id in APPROVALS:
        approval = IRIS.approval(change_set, approval_id)
        assert _objects(quads, approval, RDF_TYPE) == {PROV["Activity"], DMWP.term("Approval")}
        assert _objects(quads, approval, DCTERMS["type"]) == {APPROVAL}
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
PREFIX dmwp: <https://w3id.org/hisqu/dmw/process#>
PREFIX dmwt: <https://w3id.org/hisqu/dmw/terms#>
PREFIX prov: <http://www.w3.org/ns/prov#>
SELECT ?item ?coveredBy ?separately WHERE {
  ?merge a dmwp:Merge ; dcterms:type dmwt:Merge .
  {
    ?merge prov:wasInformedBy ?approval .
    ?approval a dmwp:Approval ; dmwp:coversVersion ?item ;
              prov:qualifiedAssociation/prov:agent ?coveredBy .
    BIND (true AS ?separately)
  } UNION {
    ?merge dmwp:coversVersion ?item ; prov:qualifiedAssociation/prov:agent ?coveredBy .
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


def test_every_merge_term_is_declared_and_every_iri_under_the_base_resolves() -> None:
    declared = {
        quad.subject.value
        for quad in pyoxigraph.parse(DMW_TERMS_TURTLE, pyoxigraph.RdfFormat.TURTLE)
        if isinstance(quad.subject, pyoxigraph.NamedNode)
    }
    quads = merge_provenance_quads(_merge(), IRIS)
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
            IRIS.resolve(iri.removeprefix(base))
