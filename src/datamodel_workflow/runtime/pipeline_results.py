"""Resolve recorded checkpoint results through the existing thread and blob store."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, replace
import json
from typing import Protocol

from pydantic import JsonValue

from datamodel_workflow.core.artifacts import ArtifactRef
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.pipeline.models import Checkpoint, PreparedRun, RecordedRun
from datamodel_workflow.pipeline.recording import (
    portable_checkpoint,
    recorded_discovered_sources,
    verified_recorded_results,
)
from datamodel_workflow.pipeline.context_reuse import (
    RecordedContext,
    recorded_context_values,
)
from datamodel_workflow.pipeline.result_lineage import ResultLineage, result_lineage
from datamodel_workflow.steps.models import StepResult
from datamodel_workflow.steps.registry import StepRegistry
from datamodel_workflow.steps.models import StepFrame, StepServices
from datamodel_workflow.steps.kinds.context import SourcesContext
from datamodel_workflow.steps.kinds.context import InstructionContext
from datamodel_workflow.datamodel.design.proposals import CQProposal, PlanProposal
from datamodel_workflow.datamodel.design.revisions import (
    ProposalDiff,
    RevisionInstruction,
    RevisionReason,
    proposal_diff,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.corpus.sources import merge_evidence_sources
from datamodel_workflow.pipeline.results import (
    ResultPorts,
    ResultResolver,
    StoredResult,
)
from datamodel_workflow.threads.pipeline import CheckpointBody, PreparedBody

from .pipeline_storage import PipelineStore
from .result_grants import ResultGrants
from datamodel_workflow.pipeline.result_grants import (
    ResultGrant,
    ResultGrantUnavailable,
)


def frozen_source_references(prepared: PreparedRun) -> tuple[DocumentRef, ...]:
    references = [document.document for document in prepared.documents]
    references.extend(prepared.recipe.materials.values())

    def visit(value: object) -> None:
        if isinstance(value, dict):
            if set(value) == set(DocumentRef.model_fields):
                references.append(DocumentRef.model_validate(value))
            else:
                for part in value.values():
                    visit(part)
        elif isinstance(value, (list, tuple)):
            for part in value:
                visit(part)

    for step in prepared.steps:
        visit(step.context)
    for result in prepared.bound_inputs.values():
        visit(result.payload)
    return tuple(dict.fromkeys(references))


@dataclass(frozen=True)
class RecordedResult:
    stored: StoredResult
    prepared: PreparedRun
    checkpoints: tuple[Checkpoint, ...]


class ResultSelector(Protocol):
    thread_id: str
    item_id: str
    stage_id: str
    sha256: str


class PipelineResults:
    def __init__(
        self,
        store: PipelineStore,
        registry: StepRegistry,
        check_sources: Callable[
            [ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]
        ],
        external_loaders: Mapping[
            str, Callable[[ArtifactRef, ThreadScope], Awaitable[StoredResult]]
        ]
        | None = None,
        *,
        grants: ResultGrants | None = None,
        readonly_sources: Callable[
            [ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]
        ]
        | None = None,
    ) -> None:
        self.store, self.registry, self.check_sources = store, registry, check_sources
        self.external_loaders = external_loaders or {}
        self.grants = grants
        self.readonly_sources = readonly_sources or check_sources
        self.resolver = ResultResolver(
            registry, ResultPorts(self.lookup, check_sources)
        )

    def discovered_sources(
        self, recorded: RecordedResult | RecordedRun
    ) -> tuple[SourceDocument, ...]:
        return recorded_discovered_sources(recorded.prepared, recorded.checkpoints)

    async def recorded(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        *,
        check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]
        | None = None,
        _path: tuple[ArtifactRef, ...] = (),
    ) -> RecordedResult:
        if reference in _path:
            raise IntegrityViolation("Recorded result inputs contain a cycle")
        origin = reference.origin
        if origin is None:
            raise InvalidRequest(
                "Saved result needs its recorded origin", code="pipeline.result_origin"
            )
        thread = await self.store.get(origin.thread_id, scope)
        preparation = next(
            (
                item.body
                for item in thread.items
                if isinstance(item.body, PreparedBody)
                and item.body.run_id == origin.attempt_id
            ),
            None,
        )
        if preparation is None:
            raise ResourceNotFound("Saved result preparation does not exist")
        prepared = await self.store.prepared_for(
            thread.model_copy(update={"prepared": preparation})
        )
        historical = thread.model_copy(update={"prepared": preparation})
        checkpoints = await self.store.checkpoints(historical)
        selected = next(
            (
                item.body
                for item in thread.items
                if isinstance(item.body, CheckpointBody)
                and item.body.run_id == origin.attempt_id
                and item.body.item_id == origin.item_id
            ),
            None,
        )
        if selected is None:
            raise ResourceNotFound("Saved result checkpoint does not exist")
        prefix = checkpoints[: selected.ordinal + 1]
        if len(prefix) != selected.ordinal + 1:
            raise IntegrityViolation("Saved checkpoint prefix is incomplete")
        verified_recorded_results(
            RecordedRun(prepared=prepared, checkpoints=prefix), self.registry
        )
        result = prefix[-1].result
        if result is None:
            raise IntegrityViolation("Saved checkpoint contains no result")
        if result.reference != reference:
            raise IntegrityViolation(
                "Saved reference differs from its recorded checkpoint"
            )
        documents = tuple(source.document for source in prepared.documents)
        recorded = RecordedResult(
            StoredResult(
                result, prepared.scope, prepared.snapshot.closure_sha256, documents
            ),
            prepared,
            prefix,
        )

        await (check_sources or self.check_sources)(
            scope, self.source_references(recorded)
        )
        await self.check_bound_results(
            prepared, check_sources=check_sources, _path=(*_path, reference)
        )
        return recorded

    async def lookup(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        *,
        check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]
        | None = None,
        _path: tuple[ArtifactRef, ...] = (),
    ) -> StoredResult:
        if reference.origin is None:
            loader = self.external_loaders.get(reference.kind)
            if loader is None:
                raise InvalidRequest(
                    "Result type has no immutable authority loader",
                    code="pipeline.result_origin",
                )
            loaded = await loader(reference, scope)
            if (
                loaded.scope != scope
                or loaded.result.reference != reference
                or json_sha256(loaded.result.payload) != reference.sha256
            ):
                raise IntegrityViolation(
                    "Immutable authority differs from its saved reference"
                )
            self.registry.codec(reference.kind).decode(loaded.result)
            await (check_sources or self.check_sources)(scope, loaded.documents)
            return loaded
        return (
            await self._authorized_recorded(
                reference, scope, check_sources=check_sources, _path=_path
            )
        ).stored

    async def _authorized_recorded(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        *,
        check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]
        | None = None,
        _path: tuple[ArtifactRef, ...] = (),
    ) -> RecordedResult:
        """Internal result authority; grants never open public producer history."""
        try:
            return await self.recorded(
                reference, scope, check_sources=check_sources, _path=_path
            )
        except ResourceNotFound:
            if self.grants is None or not self.grants.enabled:
                raise ResultGrantUnavailable(
                    "Exact result grant does not exist"
                ) from None
        grant = await self.grants.require(reference, scope)
        recorded = await self.recorded(
            reference,
            grant.producer,
            check_sources=self.granted_source_check(scope, check_sources),
            _path=_path,
        )
        # Re-read after authority/source I/O; a revocation never becomes a frozen permission.
        await self.grants.require(reference, scope)
        return replace(
            recorded,
            stored=replace(recorded.stored, authorized_consumer_scope=scope),
        )

    def granted_source_check(
        self,
        recipient: ThreadScope,
        check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]
        | None = None,
    ) -> Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]:
        async def check(
            authority: ThreadScope, references: tuple[DocumentRef, ...]
        ) -> None:
            await self.readonly_sources(authority, references)
            await (check_sources or self.readonly_sources)(recipient, references)

        return check

    def source_references(
        self, recorded: RecordedResult | RecordedRun
    ) -> tuple[DocumentRef, ...]:
        return tuple(
            dict.fromkeys(
                (
                    *frozen_source_references(recorded.prepared),
                    *(source.document for source in self.discovered_sources(recorded)),
                )
            )
        )

    async def grant_result(
        self, grant: ResultGrant, producer: ThreadScope
    ) -> ResultGrant:
        if grant.producer != producer or grant.revoked:
            raise InvalidRequest(
                "Only the producer can grant an exact result",
                code="pipeline.grant_owner",
            )
        if self.grants is None:
            raise InvalidRequest(
                "Result sharing is disabled", code="pipeline.grant_disabled"
            )
        self.grants.require_enabled()
        await self.recorded(
            grant.reference,
            producer,
            check_sources=self.granted_source_check(grant.recipient),
        )
        return await self.grants.save(grant)

    async def check_bound_results(
        self,
        prepared: PreparedRun,
        *,
        check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]
        | None = None,
        _path: tuple[ArtifactRef, ...] = (),
    ) -> None:
        references = (
            [prepared.context_reference]
            if prepared.context_reference is not None
            else []
        )
        references.extend(bound.reference for bound in prepared.bound_inputs.values())
        loaded = {
            reference: await self.lookup(
                reference,
                prepared.scope,
                check_sources=check_sources,
                _path=_path,
            )
            for reference in dict.fromkeys(references)
        }
        for bound in prepared.bound_inputs.values():
            if loaded[bound.reference].result != bound:
                raise IntegrityViolation(
                    "Frozen input differs from its recorded authority"
                )

    async def recording(
        self,
        thread_id: str,
        scope: ThreadScope,
        *,
        run_id: str | None,
        check_sources: Callable[
            [ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]
        ],
    ) -> RecordedRun:
        thread = await self.store.get(thread_id, scope)
        selected = next(
            (
                item.body
                for item in reversed(thread.items)
                if isinstance(item.body, PreparedBody)
                and (run_id is None or item.body.run_id == run_id)
            ),
            None,
        )
        if selected is None:
            raise ResourceNotFound("Recorded run does not exist")
        historical = thread.model_copy(update={"prepared": selected})
        prepared = await self.store.prepared_for(historical)
        recorded = RecordedRun(
            prepared=prepared, checkpoints=await self.store.checkpoints(historical)
        )
        verified_recorded_results(recorded, self.registry)
        await check_sources(scope, self.source_references(recorded))
        await self.check_bound_results(prepared, check_sources=check_sources)
        return recorded.model_copy(
            update={
                "checkpoints": tuple(
                    portable_checkpoint(checkpoint)
                    for checkpoint in recorded.checkpoints
                )
            }
        )

    async def lineage(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        *,
        check_sources: Callable[
            [ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]
        ],
    ) -> ResultLineage:
        recorded = await self.recorded(reference, scope, check_sources=check_sources)
        lineage = result_lineage(
            RecordedRun(prepared=recorded.prepared, checkpoints=recorded.checkpoints)
        )
        return lineage

    async def proposal_diff(
        self,
        before: ArtifactRef,
        after: ArtifactRef,
        scope: ThreadScope,
        *,
        check_sources: Callable[
            [ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]
        ],
    ) -> ProposalDiff:
        if before.kind not in ("cqs", "plan") or after.kind not in ("cqs", "plan"):
            raise InvalidRequest(
                "Question revisions require CQ or plan results",
                code="pipeline.result_diff_type",
            )
        earlier = await self.recorded(before, scope, check_sources=check_sources)
        later = await self.recorded(after, scope, check_sources=check_sources)
        previous = (
            CQProposal.model_validate_json(json.dumps(earlier.stored.result.payload))
            if before.kind == "cqs"
            else PlanProposal.model_validate_json(
                json.dumps(earlier.stored.result.payload)
            )
        )
        current = (
            CQProposal.model_validate_json(json.dumps(later.stored.result.payload))
            if after.kind == "cqs"
            else PlanProposal.model_validate_json(
                json.dumps(later.stored.result.payload)
            )
        )
        checkpoint = later.checkpoints[-1]
        step = later.prepared.steps[checkpoint.ordinal]
        inputs = dict(later.prepared.bound_inputs)
        inputs.update(
            {
                item.step_id: item.result
                for item in later.checkpoints[:-1]
                if item.result is not None
            }
        )
        target = inputs.get(step.inputs.get("target", ""))
        action = checkpoint.action
        reason = (
            RevisionReason(
                step_id=action.step_id, actor_id=action.actor_id, reason=action.reason
            )
            if action is not None and target is not None and target.reference == before
            else None
        )
        result = proposal_diff(before, previous, after, current, reason)
        frozen_instruction = step.context.get("instruction")
        if frozen_instruction is not None:
            instruction = InstructionContext.model_validate_json(
                json.dumps(frozen_instruction)
            )
            result = result.model_copy(
                update={
                    "instruction": RevisionInstruction(
                        intent=instruction.intent, correction=instruction.correction
                    )
                }
            )
        return result

    async def history(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        *,
        check_sources: Callable[
            [ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]
        ],
    ) -> RecordedRun:
        recorded = await self.recorded(reference, scope, check_sources=check_sources)
        return RecordedRun(
            prepared=recorded.prepared,
            checkpoints=tuple(
                portable_checkpoint(item) for item in recorded.checkpoints
            ),
        )

    async def lookup_item(
        self,
        thread_id: str,
        item_id: str,
        scope: ThreadScope,
        *,
        expected_kind: str | None = None,
        draft_revision: int | None = None,
    ) -> StepResult:
        """Resolve one immutable item through the ordinary recorded-result authority."""
        thread = await self.store.get(thread_id, scope)
        selected = next(
            (
                item.body
                for item in thread.items
                if isinstance(item.body, CheckpointBody)
                and item.body.item_id == item_id
            ),
            None,
        )
        if selected is None:
            raise ResourceNotFound("Selected result checkpoint does not exist")
        content = await self.store.blobs.get_blob(selected.payload_sha256)
        if content is None:
            raise IntegrityViolation("Selected checkpoint bytes are missing")
        checkpoint = Checkpoint.model_validate_json(content)
        result = checkpoint.result
        origin = result.reference.origin if result is not None else None
        if (
            result is None
            or checkpoint.run_id != selected.run_id
            or checkpoint.ordinal != selected.ordinal
            or result.reference.producer_id != checkpoint.step_id
            or origin is None
            or origin.thread_id != thread_id
            or origin.item_id != item_id
            or origin.attempt_id != checkpoint.run_id
            or origin.stage_id != checkpoint.step_id
            or (expected_kind is not None and result.reference.kind != expected_kind)
            or (draft_revision is not None and origin.draft_revision != draft_revision)
        ):
            raise InvalidRequest(
                "Selected result differs from its recorded identity",
                code="pipeline.result_selector",
            )
        return (await self.lookup(result.reference, scope)).result

    async def lookup_selector(
        self, selector: ResultSelector, scope: ThreadScope
    ) -> StepResult:
        result = await self.lookup_item(selector.thread_id, selector.item_id, scope)
        if (
            result.reference.producer_id != selector.stage_id
            or result.reference.sha256 != selector.sha256
        ):
            raise InvalidRequest(
                "Selected result differs from its recorded identity",
                code="pipeline.result_selector",
            )
        return result

    async def resolve(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        snapshot_sha256: str,
        documents: tuple[DocumentRef, ...] | None = None,
    ) -> StepResult:
        return await self.resolver.resolve(reference, scope, snapshot_sha256, documents)

    async def checking_frame(
        self, reference: ArtifactRef, scope: ThreadScope, services: StepServices
    ) -> StepFrame:
        recorded = await self.checking_recorded(reference, scope)
        return StepFrame(
            self.checking_inputs(recorded), self.checking_context(recorded), services
        )

    def checking_context(self, recorded: RecordedResult) -> dict[str, JsonValue]:
        """Preserve the producer's context and exact discovered evidence sources."""
        step = recorded.prepared.steps[recorded.checkpoints[-1].ordinal]
        context = dict(step.context)
        source_context = step.context.get("sources")
        if isinstance(source_context, dict):
            sources = SourcesContext.model_validate_json(json.dumps(source_context))
            materials = merge_evidence_sources(
                sources.materials, self.discovered_sources(recorded)
            )
            updated = sources.model_copy(update={"materials": materials}).model_dump(
                mode="json"
            )
            context["sources"] = updated
        return context

    async def recorded_context(
        self, reference: ArtifactRef, scope: ThreadScope
    ) -> RecordedContext:
        """Resolve checking facts through live authority without exposing history."""
        checked = await self.checking_recorded(reference, scope)
        values = recorded_context_values(
            tuple(
                checked.prepared.steps[checkpoint.ordinal].context
                for checkpoint in checked.checkpoints
            ),
            self.discovered_sources(checked),
        )
        await self.lookup(reference, scope)
        return RecordedContext(
            reference,
            checked.prepared.snapshot,
            checked.prepared.documents,
            values,
            checked.prepared.context_choice,
        )

    async def checking_recorded(
        self,
        reference: ArtifactRef,
        scope: ThreadScope,
        *,
        check_sources: Callable[[ThreadScope, tuple[DocumentRef, ...]], Awaitable[None]]
        | None = None,
    ) -> RecordedResult:
        """Resolve the actual producing checker through symbolic output projections."""
        recorded = await self._authorized_recorded(
            reference, scope, check_sources=check_sources
        )
        step = recorded.prepared.steps[recorded.checkpoints[-1].ordinal]
        spec = self.registry.get(step.kind)
        if spec.output_from is not None:
            target = self.checking_inputs(recorded)[spec.output_from]
            return await self.checking_recorded(
                target.reference, recorded.prepared.scope, check_sources=check_sources
            )
        return recorded

    @staticmethod
    def checking_inputs(recorded: RecordedResult) -> dict[str, StepResult]:
        step = recorded.prepared.steps[recorded.checkpoints[-1].ordinal]
        results = dict(recorded.prepared.bound_inputs)
        results.update(
            {
                checkpoint.step_id: checkpoint.result
                for checkpoint in recorded.checkpoints
                if checkpoint.result is not None
            }
        )
        try:
            return {port: results[producer] for port, producer in step.inputs.items()}
        except KeyError as error:
            raise IntegrityViolation(
                "Saved checking context has no input producer"
            ) from error

    def checker(
        self, scope: ThreadScope
    ) -> Callable[[StepResult, StepFrame], Awaitable[StageReport]]:
        async def check(result: StepResult, frame: StepFrame) -> StageReport:
            original = await self.checking_frame(
                frame.inputs["target"].reference, scope, frame.services
            )
            codec = self.registry.codec(result.reference.kind)
            if codec.check is None:
                raise IntegrityViolation("Result type has no checker")
            report = await codec.check(codec.decode(result), original)
            await self.lookup(frame.inputs["target"].reference, scope)
            return report

        return check
