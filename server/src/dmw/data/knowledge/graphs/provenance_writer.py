"""What every provenance graph of knowledge data writes alike (K-3): quads into one named
graph, typed entities and people, qualified associations with roles, the run of a step, and
the LLM route an agent ran with. The extraction result's graph (`provenance.py`) and the
run's and merge's graphs (`run_provenance.py`, `merge_provenance.py`) each build on it, so
one pattern names a role, a plan or a step run everywhere.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import DMWP, ROUTE_KIND_CLASSES, OverrideRouteKind
from dmw.kernel.dmw_terms import REQUESTED_LLM, ProvenanceRole
from dmw.kernel.errors import DmwError
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import DCTERMS, P_PLAN, PROV, RDF_TYPE
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.facts import RecordedPlacement, RecordedRoute
    from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
    from dmw.kernel.rdf import Term
    from dmw.kernel.refs import ThreadEntryRef


class ProvenanceGraphWriter:
    __slots__ = ("_graph", "_iris", "quads")

    def __init__(self, iris: KnowledgeIris, graph: Iri) -> None:
        self._iris = iris
        self._graph = graph
        self.quads: list[Quad] = []

    def add(self, subject: Iri, predicate: Iri, value: Term) -> None:
        self.quads.append(Quad(subject, predicate, value, self._graph))

    def step_run(
        self, request: ThreadEntryRef, step_key: str, placement: RecordedPlacement | None
    ) -> Iri:
        """The run of a step an activity is part of, itself part of its Thread."""
        iris = self._iris
        run = iris.step_run(request, step_key)
        thread = iris.thread(request.thread_id)
        self.add(run, RDF_TYPE, P_PLAN["Activity"])
        self.add(run, RDF_TYPE, PROV["Activity"])
        self.add(run, DCTERMS["isPartOf"], thread)
        self.add(thread, RDF_TYPE, PROV["Activity"])
        if placement is not None:
            step = iris.workflow_step(VersionRef.parse(placement.workflow), placement.key)
            self.add(run, P_PLAN["correspondsToStep"], step)
        return run

    def route(self, activity: Iri, route: RecordedRoute) -> None:
        """The LLM route an agent turn ran with, and the LLM it asked for."""
        if route.requested_model is not None:
            self.add(activity, REQUESTED_LLM, Literal(route.requested_model))
        llm_route = self._iris.llm_route(route.kind, route.name, route.requested_model)
        self.add(llm_route, RDF_TYPE, ROUTE_KIND_CLASSES[OverrideRouteKind(route.kind)])
        self.add(activity, DMWP.term("runsWith"), llm_route)

    def associate(
        self, activity: Iri, role: ProvenanceRole, agent: Iri, *, plan: Iri | None
    ) -> None:
        """`prov:wasAssociatedWith`, qualified with the role and, for the one who carried
        out the activity, the plan it followed."""
        association = self._iris.association(activity, role, agent)
        self.add(activity, PROV["wasAssociatedWith"], agent)
        self.add(activity, PROV["qualifiedAssociation"], association)
        self.add(association, RDF_TYPE, PROV["Association"])
        self.add(association, PROV["agent"], agent)
        self.add(association, PROV["hadRole"], role.iri)
        if plan is not None:
            self.add(association, PROV["hadPlan"], plan)
            self.add(plan, RDF_TYPE, PROV["Plan"])

    def entity(self, iri: Iri) -> Iri:
        self.add(iri, RDF_TYPE, PROV["Entity"])
        return iri

    def item_version(self, reference: VersionRef) -> Iri:
        """An item version, tied to its item (`dmwp:versionOf`), so a reader finds the item
        without a content version's graph; not in a result's stored graph, whose digest
        would change."""
        version = self.entity(self._iris.item_version(reference))
        self.add(version, DMWP.term("versionOf"), self._iris.item(reference.item_id))
        return version

    def person(self, iri: Iri) -> Iri:
        self.add(iri, RDF_TYPE, PROV["Person"])
        return iri


def read_version_iri(iris: KnowledgeIris, text: str) -> Iri | None:
    """The IRI of a version reference a turn or a run read, or `None` for a citation without
    a version form (a DMW vocabulary release, a person's memory): the Thread log keeps it as
    it is, and recording never fails on one. Built provisionally, awaiting acceptance (the
    orchestrator, 1 Dec 2026); how a vocabulary release is named is an open question."""
    try:
        return iris.version_reference(text)
    except DmwError:
        return None
