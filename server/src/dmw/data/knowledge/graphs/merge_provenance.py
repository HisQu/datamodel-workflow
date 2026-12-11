"""The provenance graph of a change set's merge (K-3, extended; built provisionally, awaiting
acceptance), in a named graph of its own, as a pure function of the facts and the IRI base.

The merge is a `prov:Activity` and `dmwp:Merge` (keeping `dcterms:type dmwt:Merge` as the
older form), associated with the curator who merged. It used the change set, the content
version it started from, the head that was checked and that head's check reports; it generated
the new content version, the merge commit. It `prov:wasInformedBy` each curator's approval of
that head made before it: an activity typed `prov:Activity` and `dmwp:Approval` (keeping
`dcterms:type dmwt:Approval` as the older form) that used the head, associated with its
curator, named by its review decision (`head_approvals`: every one, a curator's second too,
since each counted its own coverage); an approval of another head never counts. Each approval,
and the merge itself, `dmwp:coversVersion` the version at that head of each changed item its
review decision recorded covering (mapping `@6`; `@3` introduced coverage provisionally):
merging is the merging person's own approval of those (R-2), so a changed version no separate
approval covers shows as covered by the merge alone, and one neither covers is covered by no
recorded decision. What of a
decision's coverage counted under the project's rules is not stated: the decision records
one set of covered items, not whether each was covered as its curator, as the merging
person's own routine work or by the installation's standing. Each version at the head of
an item the change set changed is `dmwp:touchedIn` that head, `dmwp:versionOf` its item and
selected by the new content version (`dmwp:selects`, mapping `@4`): a merge refuses an item
both sides changed, so the merge commit holds exactly that version. The merge commit's
first parent, the target's head at the merge, is not recorded with the change set, so no
`prov:wasRevisionOf` is stated.
Each check run used the head it checked and generated its report; the report and each check's
result in it state their outcome (`dmwp:checkOutcome`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.content.public.process import DMWP
from dmw.content.public.project import CHECK_OUTCOMES
from dmw.data.knowledge.graphs.provenance_writer import ProvenanceGraphWriter
from dmw.data.knowledge.graphs.run_provenance import RUN_PROVENANCE_MAPPING
from dmw.kernel.dmw_terms import (
    APPROVAL,
    MERGE,
    PROVENANCE_MAPPING,
    ProvenanceRole,
)
from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
from dmw.kernel.rdf import Literal
from dmw.kernel.rdf_vocabularies import DCTERMS, PROV, RDF_TYPE, date_time_literal
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.run_facts import (
        MergeFacts,
        RecordedApproval,
        RecordedCheckRun,
    )
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.kernel.rdf import Iri, Quad


def merge_provenance_quads(facts: MergeFacts, iris: KnowledgeIris) -> list[Quad]:
    change_set_id = ChangeSetId.parse(facts.change_set_id)
    writer = _MergeWriter(iris, iris.merge_provenance_graph(change_set_id))
    writer.write(facts, change_set_id)
    return writer.quads


@final
class _MergeWriter(ProvenanceGraphWriter):
    __slots__ = ()

    def write(self, facts: MergeFacts, change_set_id: ChangeSetId) -> None:
        iris = self._iris
        self.add(self._graph, PROVENANCE_MAPPING, Literal(RUN_PROVENANCE_MAPPING))
        change_set = self.entity(iris.change_set(change_set_id))
        self.add(change_set, RDF_TYPE, DMWP.term("ChangeSet"))
        self.add(change_set, DCTERMS["identifier"], Literal(facts.change_set_id))
        project = iris.project(ProjectId.parse(facts.project_id))
        self.add(change_set, DCTERMS["isPartOf"], project)
        base, head, merged = (
            self._content_version(text) for text in (facts.base, facts.head, facts.merged)
        )
        merge = iris.merge(change_set_id)
        self.add(merge, RDF_TYPE, PROV["Activity"])
        self.add(merge, RDF_TYPE, DMWP.term("Merge"))
        self.add(merge, DCTERMS["type"], MERGE)
        self.add(merge, PROV["endedAtTime"], date_time_literal(facts.merged_at))
        for used in (change_set, base, head):
            self.add(merge, PROV["used"], used)
        self.add(merge, PROV["generated"], merged)
        self.add(merged, PROV["wasGeneratedBy"], merge)
        curator = self.person(iris.user(UserId.parse(facts.curator)))
        self.associate(merge, ProvenanceRole.CURATOR, curator, plan=None)
        for version in facts.changed:
            changed = self.item_version(VersionRef.parse(version))
            self.add(changed, DMWP.term("touchedIn"), head)
            self.add(merged, DMWP.term("selects"), changed)
        self._covers(merge, facts.merge_covered)
        for approval in facts.approvals:
            self.add(merge, PROV["wasInformedBy"], self._approval(approval, change_set_id, head))
        for check_run in facts.check_runs:
            self.add(merge, PROV["used"], self._check_run(check_run))

    def _approval(self, facts: RecordedApproval, change_set_id: ChangeSetId, head: Iri) -> Iri:
        """A curator's approval of the merged head, an activity that used it."""
        approval = self._iris.approval(change_set_id, facts.approval_id)
        self.add(approval, RDF_TYPE, PROV["Activity"])
        self.add(approval, RDF_TYPE, DMWP.term("Approval"))
        self.add(approval, DCTERMS["type"], APPROVAL)
        self.add(approval, PROV["used"], head)
        self.add(approval, PROV["endedAtTime"], date_time_literal(facts.approved_at))
        curator = self.person(self._iris.user(UserId.parse(facts.curator)))
        self.associate(approval, ProvenanceRole.CURATOR, curator, plan=None)
        self._covers(approval, facts.covered)
        return approval

    def _covers(self, decision: Iri, versions: tuple[str, ...]) -> None:
        covers = DMWP.term("coversVersion")
        for version in versions:
            self.add(decision, covers, self._iris.item_version(VersionRef.parse(version)))

    def _content_version(self, text: str) -> Iri:
        version = self.entity(self._iris.collection_version(CollectionVersionRef.parse(text)))
        self.add(version, RDF_TYPE, DMWP.term("ContentVersion"))
        return version

    def _check_run(self, facts: RecordedCheckRun) -> Iri:
        """The check run as an activity, and the report it generated; returns the report."""
        iris = self._iris
        activity = iris.check_run(facts.check_run_id)
        report = self.entity(iris.check_report(facts.check_run_id))
        self.add(activity, RDF_TYPE, PROV["Activity"])
        self.add(activity, PROV["used"], self._content_version(facts.checked))
        self.add(activity, PROV["endedAtTime"], date_time_literal(facts.ran_at))
        self.add(activity, PROV["generated"], report)
        self.add(report, PROV["wasGeneratedBy"], activity)
        self.add(report, RDF_TYPE, DMWP.term("CheckReport"))
        self.add(report, DMWP.term("checkOutcome"), CHECK_OUTCOMES[facts.status])
        for number, result in enumerate(facts.results, 1):
            node = self.entity(iris.check_result(facts.check_run_id, number))
            self.add(node, DCTERMS["isPartOf"], report)
            self.add(node, DCTERMS["identifier"], Literal(result.check_id))
            if result.title is not None:
                self.add(node, DCTERMS["title"], Literal(result.title))
            self.add(node, DMWP.term("checkOutcome"), CHECK_OUTCOMES[result.status])
        return report
