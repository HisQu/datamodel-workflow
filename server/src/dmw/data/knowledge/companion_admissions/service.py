"""Admission of witnessed companion saves against an exact exported release (CP-5)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.data.knowledge.companion_admissions.models import (
    Admission,
    AdmissionEvent,
    AdmissionState,
    BaseResult,
    CompanionCapture,
    CompanionProposal,
    CompanionProposalId,
    HumanBinding,
    ProposalForm,
    SubmittedBy,
    payload_digest,
    same_capture,
    updates_digest,
)
from dmw.data.knowledge.companion_admissions.translation import (
    classify,
    corrected_statements,
    entity_identifiers,
    map_edit,
)
from dmw.data.knowledge.domain.curation import CurationState
from dmw.data.knowledge.domain.exports import ExportState
from dmw.data.knowledge.domain.values import DatasetId
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.iri_forms import DatasetIri
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ProjectId
from dmw.kernel.rdf import Iri
from dmw.kernel.refs import ResultKey, ThreadEntryRef, VersionRef

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.data.knowledge.domain.datasets import DatasetVersion
    from dmw.data.knowledge.domain.exports import ExportRecord
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.datasets import Datasets
    from dmw.kernel.ids import UserId


class ConnectedApps:
    __slots__ = ("_context", "_datasets", "_generator_version", "_records")

    def __init__(
        self,
        context: KnowledgeContext,
        datasets: Datasets,
        *,
        generator_version: str | None = None,
    ) -> None:
        self._context = context
        self._datasets = datasets
        self._records = context.records.admissions
        self._generator_version = generator_version

    async def recover(self) -> None:
        await self._context.records.ensure_ready()

    async def publication_of(self, marker_graph: str) -> tuple[ProjectId, DatasetId, int]:
        """Resolve this installation's immutable publication before membership checks."""
        version = await self._publication(marker_graph)
        release = version.release
        return (
            ProjectId.parse(release.project_id),
            DatasetId.parse(release.dataset_id),
            release.number,
        )

    async def admit(
        self,
        capture: CompanionCapture,
        *,
        app_id: str,
        target_id: str,
        actor_user_id: UserId,
        now: datetime,
    ) -> Admission:
        digest = payload_digest(capture)
        existing = await self._records.find(app_id, capture.capture_id)
        if existing is not None:
            return same_capture(existing, digest)
        version = await self._publication(capture.marker_graph)
        receipt = await self._receipt(version, target_id)
        release = version.release
        iris = KnowledgeIris(release.iri_base)
        package = await self._datasets.export_package(version)
        # A member may be a revision (`<thread>#<entry>/r<n>`, K-11); its graph is its own.
        bases = await self._context.records.extractions.find_many(
            [ResultKey.parse(member.extraction) for member in release.members]
        )
        by_graph = {iris.extraction(base.facts.key): base for base in bases}
        assertions = [quad for graph in by_graph for quad in package.graphs.get(graph, ())]
        source_graphs = {
            iris.item_version(VersionRef.parse(document)).value
            for document in release.context.documents
        }
        model_names = set(release.context.graphs) - source_graphs
        models = [
            quad
            for graph, quads in package.graphs.items()
            if graph.value in model_names
            for quad in quads
        ]
        diff = await self._context.store.scratch_update(
            [*assertions, *models], Iri(capture.marker_graph), capture.updates
        )
        route = classify(diff, models)
        lineages = {
            graph: base.facts.instance_data.entity_root or str(base.facts.source)
            if base.facts.instance_data
            else str(base.facts.source)
            for graph, base in by_graph.items()
        }
        edit = map_edit(diff, route, assertions, models, lineages)
        corrected = None
        base_results: tuple[BaseResult, ...] = ()
        parent_id, candidate_head = None, None
        if route == "instance_correction":
            graph = (*edit.deletions, *edit.additions)[0].graph
            base = by_graph[graph]
            corrected = corrected_statements(base.facts, edit, iris)
            entity_iris = tuple(sorted(term.value for term in entity_identifiers(base.facts, iris)))
            member = next(
                member for member in release.members if member.extraction == str(base.facts.key)
            )
            base_results = (
                BaseResult(
                    result_ref=str(base.facts.key),
                    assertion_graph=graph.value,
                    digest=member.assertion_digest,
                    entity_root=lineages[graph],
                    entity_iris=entity_iris,
                ),
            )
            parent_id, candidate_head = await self._pending_candidate(
                app_id, ProjectId.parse(release.project_id), lineages[graph]
            )
        evidence = (
            tuple(
                dict.fromkeys(
                    evidence
                    for statement in corrected.statements
                    for evidence in statement.evidence
                )
            )
            if corrected
            else ()
        )
        proposal = CompanionProposal(
            proposal_id=str(CompanionProposalId.generate()),
            app_id=app_id,
            payload_digest=digest,
            updates_digest=updates_digest(capture),
            parent_proposal_id=parent_id,
            expected_candidate_head=candidate_head,
            project_id=release.project_id,
            dataset_id=release.dataset_id,
            publication_version=release.number,
            publication_digest=version.package_digest,
            export_record_id=receipt.export_id,
            target_id=target_id,
            base_results=base_results,
            additions=edit.additions,
            deletions=edit.deletions,
            preconditions=edit.deletions,
            human_binding=HumanBinding(
                issuer=capture.actor.issuer,
                subject=capture.actor.subject,
                user_id=str(actor_user_id),
            ),
            submitted_by=SubmittedBy(app_id=app_id, software=capture.software),
            delegation_ref=capture.capture_id,
            captured_at=capture.captured_at,
            received_at=now,
            route=route,
            corrected_statements=corrected,
            evidence=evidence,
            view=capture.page,
            form=ProposalForm(
                marker_graph=capture.marker_graph, generator_version=self._generator_version
            ),
            edit_kind=route,
            model_versions=release.context.model_versions,
            mapping_version=release.mapping.mapping_version,
            generator_version=self._generator_version,
        )
        stored = await self._records.insert(
            Admission(
                proposal=proposal,
                modelling_client_key=(
                    f"companion:{app_id}:{capture.capture_id}" if route == "modelling" else None
                ),
            )
        )
        return same_capture(stored, digest)

    async def pending_deliveries(self) -> tuple[Admission, ...]:
        return await self._records.pending()

    async def admission(self, app_id: str, capture_id: str) -> Admission:
        admission = await self._records.find(app_id, capture_id)
        if admission is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No admission has this capture ID.",
                details={"resource_kind": "companion_admission"},
            )
        return admission

    async def mark_delivered(
        self, app_id: str, capture_id: str, answer_ref: ThreadEntryRef
    ) -> Admission:
        admission = await self.admission(app_id, capture_id)
        if admission.state is AdmissionState.DELIVERED and admission.answer_ref == str(answer_ref):
            return admission
        self._require_route(admission, "instance_correction")
        event = AdmissionEvent.DELIVER
        return await self._records.transition(
            admission, event, admission.after(event, answer_ref=str(answer_ref))
        )

    async def mark_delivery_failed(self, app_id: str, capture_id: str, reason: str) -> Admission:
        admission = await self.admission(app_id, capture_id)
        if admission.state is AdmissionState.DELIVERY_FAILED:
            return admission
        event = AdmissionEvent.FAIL
        return await self._records.transition(
            admission, event, admission.after(event, failure=reason)
        )

    async def mark_modelling_opening(
        self, app_id: str, capture_id: str, entry_ref: ThreadEntryRef
    ) -> Admission:
        """Record the origin before calling B with the admission's durable key (CP-12.5)."""
        admission = await self.admission(app_id, capture_id)
        self._require_route(admission, "modelling")
        event = AdmissionEvent.OPEN_MODELLING
        return await self._records.transition(
            admission, event, admission.after(event, modelling_entry_ref=str(entry_ref))
        )

    async def mark_routed_to_modelling(
        self, app_id: str, capture_id: str, change_set_id: ChangeSetId
    ) -> Admission:
        admission = await self.admission(app_id, capture_id)
        self._require_route(admission, "modelling")
        if admission.state is AdmissionState.ROUTED_TO_MODELLING and admission.change_set_id == str(
            change_set_id
        ):
            return admission
        event = AdmissionEvent.ROUTE_TO_MODELLING
        return await self._records.transition(
            admission, event, admission.after(event, change_set_id=str(change_set_id))
        )

    @staticmethod
    def _require_route(admission: Admission, route: str) -> None:
        if admission.proposal.route != route:
            raise DmwError(
                ErrorCode.ILLEGAL_STATE_TRANSITION,
                "This delivery event belongs to another proposal route.",
                details={"state_machine": "companion_admission"},
            )

    async def _publication(self, marker_graph: str) -> DatasetVersion:
        iris = self._context.iris
        prefix = iris.base.value + "/"
        try:
            if not marker_graph.startswith(prefix):
                raise _unknown_publication()
            resolved = iris.resolve(marker_graph.removeprefix(prefix))
            if not isinstance(resolved, DatasetIri) or resolved.version is None:
                raise _unknown_publication()
            if iris.dataset_version(resolved.dataset_id, resolved.version).value != marker_graph:
                raise _unknown_publication()
            version = await self._context.records.versions.find(
                resolved.dataset_id, resolved.version
            )
        except DmwError as error:
            if error.code in {ErrorCode.INVALID_IDENTIFIER, ErrorCode.INVALID_VERSION_REFERENCE}:
                raise _unknown_publication() from None
            raise
        if version is None or version.release.iri_base != iris.base.value:
            raise _unknown_publication()
        return version

    async def _receipt(self, version: DatasetVersion, target_id: str) -> ExportRecord:
        exports = await self._context.records.exports.list_of(
            DatasetId.parse(version.release.dataset_id), version.release.number
        )
        for export in exports:
            if (
                export.state is ExportState.SUCCEEDED
                and export.target_id == target_id
                and export.package_digest == version.package_digest
                and export.project_id == version.release.project_id
            ):
                return export
        raise _unknown_publication()

    async def _pending_candidate(
        self, app_id: str, project_id: ProjectId, entity_root: str
    ) -> tuple[str | None, str | None]:
        for admission in await self._records.of_lineage(app_id, project_id, entity_root):
            if admission.answer_ref is None:
                continue
            result = await self._context.records.extractions.find(
                ThreadEntryRef.parse(admission.answer_ref)
            )
            if (
                result is not None
                and result.facts.project_id == str(project_id)
                and result.state is CurationState.PROPOSED
            ):
                return admission.proposal.proposal_id, result.digests.assertion
        return None, None


def _unknown_publication() -> DmwError:
    return DmwError(
        ErrorCode.COMPANION_PUBLICATION_UNKNOWN,
        "This marker does not name a publication received by the target.",
    )
