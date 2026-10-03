"""Selected, isolated draft execution over a declared external-store port.

This module supplies no transport, accepted-graph write or reasoning implementation.
The caller pins the capability declaration; only matching terminal evidence is used.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from contextlib import suppress
from types import MappingProxyType
from time import monotonic
from typing import Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, ValidationError

from datamodel_workflow.core.content_hash import json_sha256, utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.execution import BoundedExecutor
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.datamodel.validation.cq import (
    InspectedQuery,
    _evaluate_query,
    inspected_query,
)
from datamodel_workflow.datamodel.validation.identity import report_identity
from datamodel_workflow.datamodel.validation.models import (
    RdfTerm,
    SectionResult,
    StoreEvidence,
    StoreLimits,
    ValidationInput,
)
from datamodel_workflow.datamodel.validation.shacl import (
    _validate_shacl_graphs,
    _validate_shape_metadata,
)

StoreOperation = Literal["shacl", "query", "reasoning"]


class StoreCapabilities(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    operations: frozenset[StoreOperation]
    profiles: frozenset[str]
    semantics: frozenset[str]
    build_id: str


@dataclass(frozen=True)
class ActiveStoreInputs:
    data: str | None = None
    schema: str | None = None
    shapes: str | None = None
    query: InspectedQuery | None = None


@dataclass(frozen=True)
class StoreRequest:
    operation: StoreOperation
    request_sha256: str
    scope: ThreadScope
    build_id: str
    semantics_id: str
    profile: str
    input_hashes: Mapping[str, str]
    limits: StoreLimits
    inputs: ValidationInput
    active: ActiveStoreInputs


class StoreReply(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", strict=True, revalidate_instances="always"
    )
    operation: StoreOperation
    request_sha256: str
    scope: ThreadScope
    build_id: str
    semantics_id: str
    profile: str
    input_hashes: dict[str, str]
    effective_limits: StoreLimits
    terminal_status: Literal["completed", "failed", "timeout", "unsupported"]
    complete: bool
    unsupported: tuple[str, ...] = ()
    detail: str = ""
    observed_ask: bool | None = None
    observed_rows: tuple[dict[str, RdfTerm], ...] | None = None
    shacl_conforms: bool | None = None
    shacl_applicable: bool | None = None
    shacl_meta_validated: bool | None = None
    logical_consistent: bool | None = None
    unsatisfiable_classes: tuple[str, ...] = ()


class DraftStoreExecutor(Protocol):
    def __call__(self, request: StoreRequest) -> StoreReply: ...


@dataclass(frozen=True)
class StoreSelection:
    capabilities: StoreCapabilities
    scope: ThreadScope
    profile: str
    semantics_id: str
    execute: DraftStoreExecutor
    require_reasoning: bool = False
    max_seconds: float | None = None


class StoreCommandError(ValueError):
    """A terminal draft execution failure, never publication evidence."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SelectedStoreExecutor:
    def __init__(
        self,
        value: ValidationInput,
        selection: StoreSelection,
        local: BoundedExecutor,
        versions: Mapping[str, str],
    ) -> None:
        self.value, self.selection, self.local = value, selection, local
        self.versions = dict(versions)
        self.identity, self.hashes = report_identity(value, versions)
        self.evidence: list[StoreEvidence] = []
        required: set[StoreOperation] = set()
        if value.shapes is not None:
            required.add("shacl")
        if any(
            cq.query
            and cq.scope == value.policy.scope
            and cq.not_applicable_reason is None
            for cq in value.cqs
        ):
            required.add("query")
        if selection.require_reasoning:
            required.add("reasoning")
        if not required <= selection.capabilities.operations:
            raise InvalidRequest(
                "required store operation unavailable",
                code="validation.store.capability_missing",
            )
        if (
            not selection.profile.strip()
            or selection.profile not in selection.capabilities.profiles
        ):
            raise InvalidRequest(
                "required store profile unavailable",
                code="validation.store.profile_missing",
            )
        if (
            not selection.semantics_id.strip()
            or selection.semantics_id not in selection.capabilities.semantics
        ):
            raise InvalidRequest(
                "required store semantics unavailable",
                code="validation.store.semantics_missing",
            )
        if not selection.capabilities.build_id.strip():
            raise InvalidRequest(
                "store build identity required", code="validation.store.build_missing"
            )

    def check_reasoning(self) -> None:
        if self.selection.require_reasoning:
            with suppress(StoreCommandError):
                self._execute("reasoning", self._limits(self.value.policy.max_seconds))

    def _limits(self, seconds: float) -> StoreLimits:
        policy = self.value.policy
        return StoreLimits(
            min(seconds, policy.max_seconds, self.selection.max_seconds)
            if self.selection.max_seconds is not None
            else min(seconds, policy.max_seconds),
            policy.max_results,
            policy.max_triples,
        )

    def __call__[T](
        self,
        function: Callable[..., T],
        args: tuple[object, ...],
        *,
        seconds: float,
        label: str,
        kwargs: Mapping[str, object] | None = None,
    ) -> T:
        if function is _validate_shacl_graphs:
            data, schema, shapes = cast(tuple[str, str, str], args)
            # The protocol flag means the backend compiled the shapes. It does
            # not establish SHACL-SHACL conformance, which remains a local check.
            self.local(
                _validate_shape_metadata,
                (shapes,),
                seconds=seconds,
                label="SHACL shape metadata",
            )
            reply = self._execute(
                "shacl", self._limits(seconds), ActiveStoreInputs(data, schema, shapes)
            )
            return cast(T, (reply.shacl_conforms, reply.detail, reply.shacl_applicable))
        if function is _evaluate_query:
            data, query, _max_results = cast(tuple[str, str, int], args)
            inspection = self.local(
                inspected_query, (query,), seconds=seconds, label="store CQ syntax"
            )
            reply = self._execute(
                "query",
                self._limits(seconds),
                ActiveStoreInputs(data=data, query=inspection),
            )
            rows = (
                list(reply.observed_rows) if reply.observed_rows is not None else None
            )
            return cast(T, (reply.observed_ask, rows, list(inspection.references)))
        return self.local(function, args, seconds=seconds, label=label, kwargs=kwargs)

    def build_request(
        self, operation: StoreOperation, limits: StoreLimits, active: ActiveStoreInputs
    ) -> StoreRequest:
        selected = self.selection
        hashes = dict(self.hashes)
        for key, text in (
            ("@active_data", active.data),
            ("@active_schema", active.schema),
            ("@active_shapes", active.shapes),
            ("@query", active.query.text if active.query else None),
        ):
            if text is not None:
                hashes[key] = utf8_sha256(text)
        request_hash = json_sha256(
            {
                "validation": self.identity,
                "operation": operation,
                "scope": selected.scope.model_dump(mode="json"),
                "build": selected.capabilities.build_id,
                "semantics": selected.semantics_id,
                "profile": selected.profile,
                "inputs": hashes,
                "limits": asdict(limits),
            }
        )
        return StoreRequest(
            operation=operation,
            request_sha256=request_hash,
            scope=selected.scope,
            build_id=selected.capabilities.build_id,
            semantics_id=selected.semantics_id,
            profile=selected.profile,
            input_hashes=MappingProxyType(hashes),
            limits=limits,
            inputs=self.value,
            active=active,
        )

    def _execute(
        self,
        operation: StoreOperation,
        limits: StoreLimits,
        active: ActiveStoreInputs = ActiveStoreInputs(),
    ) -> StoreReply:
        request = self.build_request(operation, limits, active)
        reply: StoreReply | None = None
        code = "validation.store.reply_invalid"
        started = monotonic()
        try:
            reply = StoreReply.model_validate(self.selection.execute(request))
            code = self._reply_code(request, reply)
            if monotonic() - started > limits.max_seconds:
                code = "validation.store.timeout"
        except TimeoutError:
            code = "validation.store.timeout"
        except ValidationError:
            code = "validation.store.reply_invalid"
        except InvalidRequest:
            code = "validation.store.inputs_changed"
        except (OSError, ValueError):
            code = "validation.store.unavailable"
        self.record_evidence(request, reply, code)
        if code:
            raise StoreCommandError(code)
        assert reply is not None
        return reply

    def record_evidence(
        self, request: StoreRequest, reply: StoreReply | None, code: str
    ) -> None:
        outcome = SectionResult(
            "passed"
            if not code
            else "failed"
            if code == "validation.store.logical_failure"
            else "unavailable",
            code or "isolated store check completed",
        )
        self.evidence.append(
            StoreEvidence(
                operation=request.operation,
                request_sha256=request.request_sha256,
                scope=request.scope,
                build_id=request.build_id,
                semantics_id=request.semantics_id,
                profile=request.profile,
                input_hashes=dict(request.input_hashes),
                effective_limits=reply.effective_limits if reply else request.limits,
                outcome=outcome,
                complete=reply.complete if reply else False,
                unsupported=reply.unsupported if reply else (),
                observed_ask=reply.observed_ask if reply else None,
                observed_rows=reply.observed_rows if reply else None,
                shacl_conforms=reply.shacl_conforms if reply else None,
                shacl_applicable=reply.shacl_applicable if reply else None,
                logical_consistent=reply.logical_consistent if reply else None,
                unsatisfiable_classes=reply.unsatisfiable_classes if reply else (),
                code=code or None,
                reply_binding={
                    "request_sha256": reply.request_sha256,
                    "scope": reply.scope.model_dump_json(),
                    "build_id": reply.build_id,
                    "semantics_id": reply.semantics_id,
                    "profile": reply.profile,
                    "input_hashes_sha256": json_sha256(reply.input_hashes),
                }
                if reply
                else {},
            )
        )

    def _reply_code(
        self,
        request: StoreRequest,
        reply: StoreReply,
    ) -> str:
        if (
            reply.operation,
            reply.request_sha256,
            reply.scope,
            reply.build_id,
            reply.semantics_id,
            reply.profile,
            reply.input_hashes,
        ) != (
            request.operation,
            request.request_sha256,
            request.scope,
            request.build_id,
            request.semantics_id,
            request.profile,
            request.input_hashes,
        ):
            return "validation.store.identity_mismatch"
        # Historical ValidationInput contains mutable nested mappings. Reverify until
        # its existing preparation boundary can freeze them without changing codecs.
        if report_identity(self.value, self.versions)[0] != self.identity:
            return "validation.store.inputs_changed"
        if reply.effective_limits != request.limits:
            return "validation.store.limits_mismatch"
        if reply.terminal_status == "timeout":
            return "validation.store.timeout"
        if reply.unsupported or reply.terminal_status == "unsupported":
            return "validation.store.unsupported"
        if reply.terminal_status != "completed":
            return "validation.store.execution_failed"
        if not reply.complete:
            return "validation.store.incomplete"
        if request.operation == "shacl" and (
            reply.shacl_meta_validated is not True
            or reply.shacl_conforms is None
            or reply.shacl_applicable is None
        ):
            return "validation.store.shacl_result_missing"
        if request.operation == "query":
            return self._answer_code(request, reply)
        if request.operation == "reasoning":
            if reply.logical_consistent is None:
                return "validation.store.reasoning_result_missing"
            if not reply.logical_consistent or reply.unsatisfiable_classes:
                return "validation.store.logical_failure"
        return ""

    def _answer_code(
        self,
        request: StoreRequest,
        reply: StoreReply,
    ) -> str:
        inspection = request.active.query
        assert inspection is not None
        if inspection.operation == "ASK" and (
            reply.observed_ask is None or reply.observed_rows is not None
        ):
            return "validation.store.answer_invalid"
        if inspection.operation == "SELECT" and (
            reply.observed_rows is None or reply.observed_ask is not None
        ):
            return "validation.store.answer_invalid"
        if (
            reply.observed_rows is not None
            and len(reply.observed_rows) > request.limits.max_results
        ):
            return "validation.store.result_limit"
        if reply.observed_rows is not None and any(
            not set(row) <= set(inspection.variables) for row in reply.observed_rows
        ):
            return "validation.store.answer_invalid"
        return ""


def select_store_execution(
    value: ValidationInput,
    selection: StoreSelection | None,
    local: BoundedExecutor,
    versions: Mapping[str, str],
) -> tuple[SelectedStoreExecutor | None, BoundedExecutor, dict[str, str]]:
    recorded_versions = dict(versions)
    if selection is None:
        return None, local, recorded_versions
    recorded_versions.update(
        store_build=selection.capabilities.build_id,
        store_profile=selection.profile,
        store_semantics=selection.semantics_id,
        store_reasoning=str(selection.require_reasoning),
        store_scope=selection.scope.model_dump_json(),
    )
    executor = SelectedStoreExecutor(value, selection, local, recorded_versions)
    return executor, executor, recorded_versions
