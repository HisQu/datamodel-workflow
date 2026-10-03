"""Offline validation inputs and machine-readable outcomes."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
import json
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter
from datamodel_workflow.core.scopes import ThreadScope

from datamodel_workflow.rdf.graphs import ContentInput as ContentInput
from datamodel_workflow.rdf.graphs import RdfInput as RdfInput

CheckStatus = Literal["passed", "failed", "skipped", "unavailable"]
Scope = Literal["document", "segment", "corpus"]
TermKind = Literal["uri", "literal", "bnode"]


@dataclass(frozen=True)
class RdfTerm:
    kind: TermKind
    value: str
    datatype: str | None = None
    language: str | None = None


_XSD_STRING = "http://www.w3.org/2001/XMLSchema#string"


def comparable_rdf_term(term: RdfTerm) -> RdfTerm:
    """Treat bare strings and explicit xsd:string as one RDF 1.1 term.

    Preserve the original term in reports and drafts. Other datatype, lexical,
    and language distinctions remain exact.
    """
    if (
        term.kind == "literal"
        and term.datatype == _XSD_STRING
        and term.language is None
    ):
        return RdfTerm("literal", term.value)
    return term


@dataclass(frozen=True)
class ExpectedAnswer:
    """An oracle exists only with an explicit review revision."""

    reviewed_revision: str
    ask: bool | None = None
    rows: tuple[Mapping[str, RdfTerm], ...] | None = None


@dataclass(frozen=True)
class CompetencyQuestion:
    cq_id: str
    question: str
    origin: str
    revision: str
    module_id: str
    scope: Scope
    query: str | None = None
    ordered: bool = False
    expected: ExpectedAnswer | None = None
    not_applicable_reason: str | None = None
    applicability_review_revision: str | None = None
    source_commit_sha: str | None = None
    reviewed_revision: str | None = None


@dataclass(frozen=True)
class RegressionFixture:
    fixture_id: str
    abox: RdfInput
    reviewed_revision: str
    expected_by_cq: Mapping[str, ExpectedAnswer] = field(default_factory=dict)


@dataclass(frozen=True)
class ValidationPolicy:
    scope: Scope = "document"
    inference: Literal["none"] = "none"
    max_seconds: float = 5.0
    max_results: int = 1000
    max_triples: int = 100_000
    require_reviewed: bool = False
    require_shapes: bool = False
    require_robot: bool = False
    version: str = "wp10-asserted-v1"


_POLICY = TypeAdapter(ValidationPolicy)


def validated_policy(raw: object) -> ValidationPolicy:
    """Check one policy contract without changing accepted numeric hash inputs."""
    if isinstance(raw, ValidationPolicy):
        values = asdict(raw)
    elif isinstance(raw, dict):
        values = raw
    else:
        raise ValueError("invalid validation policy: expected an object")
    try:
        _POLICY.validate_json(
            json.dumps(values, allow_nan=False), strict=True, extra="forbid"
        )
    except (TypeError, ValueError) as error:
        raise ValueError(f"invalid validation policy: {error}") from error
    # Pydantic turns an accepted integer timeout into a float. The original
    # representation participates in the established report identity.
    return raw if isinstance(raw, ValidationPolicy) else ValidationPolicy(**values)


@dataclass(frozen=True)
class ValidationInput:
    closure_sha256: str
    modules: tuple[RdfInput, ...]
    abox: RdfInput
    shapes: RdfInput | None = None
    cqs: tuple[CompetencyQuestion, ...] = ()
    policy: ValidationPolicy = field(default_factory=ValidationPolicy)
    # Owned terms without mandatory constraints require an explicit reason.
    owned_terms: tuple[str, ...] = ()
    unconstrained_terms: Mapping[str, str] = field(default_factory=dict)
    manifest_json: bytes | None = None
    shapes_origin: str | None = None
    shapes_review_revision: str | None = None
    accepted_examples: tuple[RegressionFixture, ...] = ()
    cq_catalogues: Mapping[str, ContentInput] = field(default_factory=dict)
    # Precommit publication: base closure stays pinned while owned candidate bytes
    # have a separate source-tree identity, independent of the eventual commit SHA.
    candidate_tree_sha256: str | None = None
    candidate_owned_paths: tuple[str, ...] = ()
    candidate_source_hashes: Mapping[str, str] = field(default_factory=dict)
    candidate_shape_modules: tuple[RdfInput, ...] = ()
    # A review of the current candidate ABox is separate from catalogue and
    # accepted-example expectations. None retains the older checker contract.
    current_sample_expectations: Annotated[
        Mapping[str, ExpectedAnswer] | None,
        Field(exclude_if=lambda value: value is None),
    ] = None


def is_applicable_cq(cq: CompetencyQuestion, scope: Scope) -> bool:
    return cq.scope == scope and cq.not_applicable_reason is None


def applicable_cqs(value: ValidationInput) -> tuple[CompetencyQuestion, ...]:
    """Questions whose reviewed answers must be checked on this sample."""
    return tuple(cq for cq in value.cqs if is_applicable_cq(cq, value.policy.scope))


@dataclass(frozen=True)
class SectionResult:
    status: CheckStatus
    detail: str
    issues: tuple[str, ...] = ()

    @property
    def blocking(self) -> bool:
        return self.status in {"failed", "unavailable"}


@dataclass(frozen=True)
class CQResult:
    cq_id: str
    execution: SectionResult
    comparison: SectionResult
    observed_ask: bool | None = None
    observed_rows: tuple[Mapping[str, RdfTerm], ...] | None = None

    @property
    def blocking(self) -> bool:
        return self.execution.blocking or self.comparison.blocking


@dataclass(frozen=True)
class RegressionResult:
    fixture_id: str
    shacl: SectionResult
    cqs: tuple[CQResult, ...]

    @property
    def blocking(self) -> bool:
        return self.shacl.blocking or any(cq.blocking for cq in self.cqs)


@dataclass(frozen=True)
class StoreLimits:
    max_seconds: float
    max_results: int
    max_triples: int


@dataclass(frozen=True)
class StoreEvidence:
    operation: Literal["shacl", "query", "reasoning"]
    request_sha256: str
    scope: ThreadScope
    build_id: str
    semantics_id: str
    profile: str
    input_hashes: Mapping[str, str]
    effective_limits: StoreLimits
    outcome: SectionResult
    complete: bool = False
    unsupported: tuple[str, ...] = ()
    observed_ask: bool | None = None
    observed_rows: tuple[Mapping[str, RdfTerm], ...] | None = None
    shacl_conforms: bool | None = None
    shacl_applicable: bool | None = None
    logical_consistent: bool | None = None
    unsatisfiable_classes: tuple[str, ...] = ()
    code: str | None = None
    reply_binding: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class DatasetCheckReport:
    report_sha256: str
    input_hashes: Mapping[str, str]
    syntax: SectionResult
    vocabulary: SectionResult
    shape_syntax: SectionResult
    shacl: SectionResult
    catalogue: SectionResult
    cqs: tuple[CQResult, ...]
    robot: SectionResult
    regressions: tuple[RegressionResult, ...] = ()
    tool_versions: Mapping[str, str] = field(default_factory=dict)
    shape_suggestions: tuple[ShapeSuggestion, ...] = ()
    unsupported_derivations: tuple[str, ...] = ()
    store_evidence: Annotated[
        tuple[StoreEvidence, ...], Field(exclude_if=lambda value: not value)
    ] = ()

    @property
    def blocking(self) -> bool:
        sections = (
            self.syntax,
            self.vocabulary,
            self.shape_syntax,
            self.shacl,
            self.catalogue,
            self.robot,
        )
        return (
            any(section.blocking for section in sections)
            or any(result.blocking for result in self.cqs)
            or any(regression.blocking for regression in self.regressions)
            or any(item.outcome.blocking for item in self.store_evidence)
        )


@dataclass(frozen=True)
class ShapeSuggestion:
    """Review proposal only; never automatically added to checked SHACL."""

    target_class: str
    path: str
    value_class: str | None = None
    datatype: str | None = None
    min_count: None = None
    status: Literal["unreviewed"] = "unreviewed"
