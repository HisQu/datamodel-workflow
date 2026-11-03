"""Validated plan and assembly manifests (processes.md P-17). No graph copies."""

from __future__ import annotations

from collections import Counter
from typing import Annotated, Literal, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.content.process.definition_values import DefinitionModel
from dmw.kernel.json_forms import JcsDigest, jcs_digest
from dmw.kernel.reference_texts import (
    CollectionVersionRefText,
    SegmentRefText,
    ThreadEntryRefText,
    VersionRefText,
)
from dmw.kernel.refs import SegmentRef

BATCH_PLAN_SCHEMA = "dmw-batch-plan/1"
ABOX_BATCH_SCHEMA = "dmw-abox-batch/1"
BATCH_RUN_SCHEMA = "dmw-batch-run/1"
Nonnegative = Annotated[int, Field(ge=0)]
ByteDigest = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
"""`sha256:` of bytes: here the frozen source scope's listing (`source_scope@1`)."""


class BatchParameters(DefinitionModel):
    context_tokens: Annotated[int, Field(ge=1)] = 32768
    prefix_tokens: Nonnegative = 0
    output_tokens: Nonnegative = 4096
    earlier_context_tokens: Nonnegative = 1024
    batch_size: Annotated[int, Field(ge=1)] = 1
    head_segment_type: str = "head"
    regest_segment_type: str = "subentry"
    complexity: Annotated[float, Field(ge=1, allow_inf_nan=False)] = 1.0
    complexity_overrides: dict[
        VersionRefText, Annotated[float, Field(ge=1, allow_inf_nan=False)]
    ] = Field(default_factory=dict)
    maximum_vitae: Nonnegative = Field(default=0, exclude_if=lambda value: value == 0)
    """The most vitae one plan takes; 0, no cap. A Workflow that reviews one vita per Run
    sets 1, so a larger selection is refused before any unit runs (E4). Left out when 0,
    so earlier plans keep their bytes."""


class BatchBudget(DefinitionModel):
    context_tokens: Nonnegative
    prefix_tokens: Nonnegative
    output_tokens: Nonnegative
    earlier_context_tokens: Nonnegative
    batch_size: Annotated[int, Field(ge=1)]


class BatchSource(DefinitionModel):
    vita: VersionRefText
    head: SegmentRefText
    regests: tuple[SegmentRefText, ...]
    head_role: Literal["context"] = "context"

    @model_validator(mode="after")
    def source_segments_match_document(self) -> Self:
        if self.head in self.regests or any(
            str(SegmentRef.parse(ref).document) != self.vita for ref in (self.head, *self.regests)
        ):
            message = "heads are context and all segments belong to their source document"
            raise ValueError(message)
        return self


class BatchUnitVita(BatchSource):
    part: Annotated[int, Field(ge=1)]
    parts: Annotated[int, Field(ge=1)]


class BatchUnit(DefinitionModel):
    unit: str
    vitae: tuple[BatchUnitVita, ...] = Field(min_length=1)
    depends_on: tuple[str, ...]
    estimated_tokens: Nonnegative
    reason: str


class UnplannableVita(DefinitionModel):
    vita: VersionRefText
    reason: str


class BatchPlanContent(DefinitionModel):
    format: Literal["dmw-batch-plan/1"]
    budget: BatchBudget
    units: tuple[BatchUnit, ...]
    unplannable: tuple[UnplannableVita, ...]
    sources: tuple[BatchSource, ...]
    source_refs: tuple[str, ...]
    scope_digest: ByteDigest
    estimator: Literal["chars_div_4@1"]
    planner: Literal["plan_batches@1"]
    parameters: BatchParameters
    plan_digest: JcsDigest
    model: CollectionVersionRefText
    corpus_version: CollectionVersionRefText | None = None
    workflow: VersionRefText | None

    @model_validator(mode="after")
    def valid_plan(self) -> Self:
        sources = {source.vita: source for source in self.sources}
        omitted = {vita.vita for vita in self.unplannable}
        if len(sources) != len(self.sources) or not omitted <= sources.keys():
            message = "source vitae must be unique and include unplannable vitae"
            raise ValueError(message)
        earlier: set[str] = set()
        actual: Counter[tuple[str, str]] = Counter()
        represented: set[str] = set()
        for unit in self.units:
            if unit.unit in earlier or not set(unit.depends_on) <= earlier:
                message = "unit ids are unique and dependencies name earlier units"
                raise ValueError(message)
            earlier.add(unit.unit)
            for vita in unit.vitae:
                source = sources.get(vita.vita)
                if source is None or vita.vita in omitted or vita.head != source.head:
                    message = "unit vitae and context heads must match selected sources"
                    raise ValueError(message)
                if vita.part > vita.parts:
                    message = "part exceeds parts"
                    raise ValueError(message)
                represented.add(vita.vita)
                actual.update((vita.vita, regest) for regest in vita.regests)
        expected = Counter(
            (s.vita, r) for s in self.sources if s.vita not in omitted for r in s.regests
        )
        if (
            actual != expected
            or any(count != 1 for count in expected.values())
            or represented != sources.keys() - omitted
        ):
            message = "every selected plannable regest occurs exactly once"
            raise ValueError(message)
        plain = self.model_dump(mode="json", include={"format", "budget", "units", "unplannable"})
        for unit_value in plain["units"]:
            for vita_value in unit_value["vitae"]:
                vita_value.pop("head_role")
        # The batch plan's own value (`BatchPlan.plain_value`).
        if jcs_digest(plain) != self.plan_digest:
            message = "plan digest does not match its canonical plan"
            raise ValueError(message)
        return self


class AboxBatchContent(DefinitionModel):
    format: Literal["dmw-abox-batch/1"]
    vita: VersionRefText
    plan_digest: JcsDigest
    required_units: tuple[str, ...]
    part_outputs: tuple[ThreadEntryRefText, ...]
    complete: bool
    missing_units: tuple[str, ...]
    membership: tuple[tuple[ThreadEntryRefText, ...], ...]
    digest: JcsDigest
    assembly_tool: Literal["assemble_vita_abox@1"]
    stale_units: tuple[str, ...] = Field(default=(), exclude_if=lambda units: not units)
    """Missing units whose output was there but is no longer current: its unit changed it
    since, or it was made from an earlier part that changed since (E4). Left out when
    empty, so earlier manifests keep their bytes."""

    @model_validator(mode="after")
    def valid_membership(self) -> Self:
        if any(not set(members) <= set(self.part_outputs) for members in self.membership):
            message = "statement membership must refer to listed part outputs"
            raise ValueError(message)
        if not set(self.missing_units) <= set(self.required_units) or self.complete != (
            not self.missing_units
        ):
            message = "completeness must match missing required units"
            raise ValueError(message)
        if not set(self.stale_units) <= set(self.missing_units):
            message = "a stale unit counts as missing"
            raise ValueError(message)
        if len(self.part_outputs) != len(self.required_units) - len(set(self.missing_units)):
            message = "an assembly lists one part output for each required unit not missing"
            raise ValueError(message)
        return self


class BatchRunUnit(DefinitionModel):
    unit: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    thread: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    """The unit's child Thread: the sub-Run that ran it."""
    output: ThreadEntryRefText
    """Its final instance-data output when the batch finished."""


class BatchRunContent(DefinitionModel):
    """What `run_plan_units@1` ran: its batch, the reviewed plan and each unit's sub-Run
    and final output (E4). It copies no graph."""

    format: Literal["dmw-batch-run/1"]
    batch: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    plan_digest: JcsDigest
    workflow: VersionRefText
    """The Workflow each unit ran."""
    units: tuple[BatchRunUnit, ...]
    pilot: Annotated[str, StringConstraints(min_length=1, max_length=100)] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """The pilot batch that vetted a large batch (R10); absent for a pilot itself."""
