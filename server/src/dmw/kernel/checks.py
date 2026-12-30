"""The check contract: one call runs consistency checks, shapes and competency questions on
a model version plus data, and returns one typed report (FR-DATA-7).

Owned by knowledge data (module D), which provides the engine; spec:
docs/components/checks.md. The types live in the kernel because project content (B) calls
the contract and may not import D (architecture §4.3). They name no library, so an
engine (the embedded one, NRESE, a bounded worker) can be swapped without changing any
caller.

One pipeline, in this order (F72): reasoning under the engine's `ReasoningProfile`, then
consistency on the closure, then shapes, then the test data, then competency questions. The
definition checks in code come before all of them: a commit that fails them is refused, so
no check run sees it.

A check never passes partly: whatever stops it early makes it `CANNOT_RUN` with a reason. A
competency question passes only by giving its expected answer; one without a query or an
expected answer is `NOT_CHECKED` (H-01).

A candidate is accepted only on a report that reasoned (`acceptance_gate`, E3): one without
the consistency result could not show it consistent, so it reads `CANNOT_RUN`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, Final, Protocol

if TYPE_CHECKING:
    from collections.abc import Iterable

CONSISTENCY_CHECK_ID: Final = "consistency"
UNSATISFIABLE_CLASSES_CHECK_ID: Final = "unsatisfiable_classes"
DL_CONSISTENCY_CHECK_ID: Final = "dl_consistency"
DL_UNSATISFIABLE_CLASSES_CHECK_ID: Final = "dl_unsatisfiable_classes"
"""The two checks of an OWL 2 DL classification (ADR-0049 decision 7), apart from OWL 2 RL's."""
HELD_GRAPH_IRI: Final = "urn:dmw:check-run:held"
"""The named graph checks may read the run's held vocabularies in (`CheckRequest.held`)."""


class ReasoningProfile(StrEnum):
    """The OWL 2 profile an engine reasons in (`data.checks.reasoning_profile`), or a check
    asks for (`CheckRequest.reasoning_profile`, R8)."""

    OWL_2_RL = "owl_2_rl"
    OWL_2_DL = "owl_2_dl"
    """Full OWL 2 DL: a check may ask for it, but no engine here reasons in it yet. It joins
    when NRESE runs it (Q-4; no Konclude, V17); until then a check that asks for it cannot
    run."""

    @property
    def label(self) -> str:
        """The profile's name as the OWL 2 profiles document writes it."""
        return {ReasoningProfile.OWL_2_RL: "OWL 2 RL", ReasoningProfile.OWL_2_DL: "OWL 2 DL"}[self]


class InferenceMode(StrEnum):
    NONE = "none"
    """The graphs as written."""
    OWL_2_RL = "owl_2_rl"
    """The graphs with their OWL 2 RL closure."""


class CheckKind(StrEnum):
    SHAPES = "shapes"
    COMPETENCY_QUESTION = "competency_question"
    CONSISTENCY = "consistency"
    UNSATISFIABLE_CLASSES = "unsatisfiable_classes"
    TEST_DATA = "test_data"
    """Data checked on its own with the model: the shapes must report what it expects."""
    RUN = "run"
    """The run as a whole: the one `cannot_run` result of a run refused before any check
    ran, such as one that asks for more checks than a run may hold; or module B's one
    `not_checked` result of process checks left out."""


class CheckStatus(StrEnum):
    PASSED = "pass"
    FAILED = "fail"
    CANNOT_RUN = "cannot_run"
    NOT_CHECKED = "not_checked"
    """A competency question with nothing to compare: no query, or no expected answer. It
    never passes, and needs no acknowledgement: it asks, it does not check (PG-4). Also a run's
    process checks that its caller left out (module B's `PROCESS_GRAPH_NOT_CHECKED`, PRV-197)."""


OPEN_CHECK_STATUSES: Final = frozenset({CheckStatus.FAILED, CheckStatus.CANNOT_RUN})
"""The results a reviewer must look at before an item counts as fine."""


class CannotRunReason(StrEnum):
    INPUT_TOO_LARGE = "input_too_large"
    INFERENCE_TOO_LARGE = "inference_too_large"
    TIME_LIMIT_EXCEEDED = "time_limit_exceeded"
    RESULT_TOO_LARGE = "result_too_large"
    INVALID_INPUT = "invalid_input"
    INVALID_SHAPES = "invalid_shapes"
    INVALID_QUERY = "invalid_query"
    INVALID_EXPECTED_RESULT = "invalid_expected_result"
    ENGINE_FAILED = "engine_failed"
    TOO_MANY_CHECKS = "too_many_checks"
    """The run asks for more checks than `maximum_checks_per_run`; none ran."""
    REPORT_TOO_LARGE = "report_too_large"
    """What the report must hold cannot fit its stored size; nothing was checked or kept."""
    PROFILE_UNAVAILABLE = "profile_unavailable"
    """The run asks for a reasoning profile the engine does not reason in; none ran (R8)."""
    UNDECIDED = "undecided"
    """The OWL 2 DL engines did not decide it (a budget, a construct they lack); the summary
    gives their reason. Never a pass (ADR-0049 decision 7)."""

    @property
    def is_transient(self) -> bool:
        """Running the same check again may succeed: the engine stopped it, not the input."""
        return self in _TRANSIENT_CANNOT_RUN_REASONS


_TRANSIENT_CANNOT_RUN_REASONS: Final = frozenset(
    {CannotRunReason.TIME_LIMIT_EXCEEDED, CannotRunReason.ENGINE_FAILED}
)


class FindingSeverity(StrEnum):
    VIOLATION = "violation"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True, slots=True)
class RdfGraphSource:
    """One RDF graph to check, in Turtle. `name` says what it is, such as a `VersionRef`."""

    name: str
    turtle: bytes


@dataclass(frozen=True, slots=True)
class DerivationRule:
    """A SPARQL CONSTRUCT whose triples the OWL 2 RL closure takes in, repeated with the
    reasoning until a round adds nothing (checks.md DR-1). What it gives is derived: the
    closure holds it, the recorded graph never does. `name` says what it is, such as a
    `VersionRef`."""

    name: str
    construct: str


@dataclass(frozen=True, slots=True)
class BooleanAnswer:
    """An `ASK` query must give `value`."""

    value: bool


@dataclass(frozen=True, slots=True)
class AtLeastOneSolution:
    """The query must give at least one solution (or triple)."""


@dataclass(frozen=True, slots=True)
class ExactSolutions:
    """A `SELECT` query must give exactly these solutions, in any order (a multiset).

    Each row holds one term per variable, in N-Triples syntax, or `None` for unbound.
    """

    variables: tuple[str, ...]
    rows: tuple[tuple[str | None, ...], ...]


type ExpectedAnswer = BooleanAnswer | AtLeastOneSolution | ExactSolutions


@dataclass(frozen=True, slots=True)
class ShapesCheck:
    check_id: str
    shapes: RdfGraphSource
    inference: InferenceMode
    title: str | None = None
    """The shapes item's name, which each result of the check repeats."""
    recorded_shapes: tuple[str, ...] = ()
    """IRIs of node shapes that judge the graph as recorded, whatever `inference` says: a
    rule such as "data never state a derived value" (DR-3)."""


@dataclass(frozen=True, slots=True)
class CompetencyQuestionCheck:
    check_id: str
    title: str
    """The question in words, which its result repeats (H-01)."""
    query: str | None
    """`None`: the question has no query yet, so it is `NOT_CHECKED`."""
    expected: ExpectedAnswer | None
    """`None`: the query still runs, so a query that cannot run is `CANNOT_RUN` like any
    other; one that runs leaves the question `NOT_CHECKED`."""
    inference: InferenceMode
    test_data: str | None = None
    """The check ID of the test data it is asked over, with the model, instead of the
    request's data (X-05)."""


@dataclass(frozen=True, slots=True)
class ShapeViolation:
    """One violation the shapes report on test data: its focus node in N-Triples syntax and
    the constraint that found it, as findings name them (`sh:MinCountConstraintComponent`)."""

    focus: str
    rule: str


@dataclass(frozen=True, slots=True)
class TestDataCheck:
    """Data checked on its own with the model (X-05): every shapes check of the request runs
    on it, and together they must report exactly `expected_violations`, in any order (a
    multiset). Empty: the data must conform. So data that must fail shows whether a shape
    still fires, and a shape that never fires cannot pass as if it held."""

    __test__: ClassVar[bool] = False
    """Not a pytest test class, whatever its name says."""

    check_id: str
    title: str
    data: RdfGraphSource
    expected_violations: tuple[ShapeViolation, ...]


@dataclass(frozen=True, slots=True)
class ContextGraph:
    """A named graph checks may read with `GRAPH <iri>` but never check (checks.md TA-2):
    no shape targets its nodes and the OWL 2 RL closure leaves it out."""

    iri: str
    sources: tuple[RdfGraphSource, ...]
    problem: str | None = None
    """Why the graph could not be built; every check is then `cannot_run` (`invalid_input`),
    never a pass that read a partial graph."""


@dataclass(frozen=True, slots=True)
class CheckRequest:
    """What to check (`model` plus `data`), which checks to run on it, and the read-only
    context graphs they may consult."""

    model: tuple[RdfGraphSource, ...]
    data: tuple[RdfGraphSource, ...]
    shapes_checks: tuple[ShapesCheck, ...]
    competency_question_checks: tuple[CompetencyQuestionCheck, ...]
    run_consistency_checks: bool
    context_graphs: tuple[ContextGraph, ...] = ()
    test_data_checks: tuple[TestDataCheck, ...] = ()
    """Each with the model only, never with `data` or another's data."""
    reasoning_profile: ReasoningProfile | None = None
    """The profile whose closure the checks must reason on (R8); `None`: the engine's own.
    An engine that does not reason in it runs none of them: each is `cannot_run`
    (`PROFILE_UNAVAILABLE`), never a pass on another profile's closure."""
    derivation_rules: tuple[DerivationRule, ...] = ()
    """Run in this order on every closure of the run, the test data's included (DR-1)."""
    held: tuple[RdfGraphSource, ...] = ()
    """Vocabularies the model holds because one of its modules imports them (package
    held-imports): reasoned on, so their axioms are
    in every closure of the run and the consistency checks read them, but never checked: no
    shape targets their nodes and no question reads their triples, asserted or entailed by
    them alone. Only what the checked graphs add with them is checked. Checks may read them, as
held, in the named graph `HELD_GRAPH_IRI`."""

    def requested_check_ids(self) -> tuple[str, ...]:
        """The IDs the report answers, in its order; unless the run holds more checks than
        an engine allows, when the report has one `run` result instead (`TOO_MANY_CHECKS`)."""
        consistency = (
            (CONSISTENCY_CHECK_ID, UNSATISFIABLE_CLASSES_CHECK_ID)
            if self.run_consistency_checks
            else ()
        )
        return (
            *consistency,
            *(check.check_id for check in self.shapes_checks),
            *(check.check_id for check in self.test_data_checks),
            *(check.check_id for check in self.competency_question_checks),
        )


@dataclass(frozen=True, slots=True)
class InvolvedTriple:
    """A triple a finding rests on, in N-Triples syntax; `asserted` false if inferred."""

    n_triples: str
    asserted: bool


@dataclass(frozen=True, slots=True)
class CheckFinding:
    message: str
    severity: FindingSeverity
    focus: str | None
    """The term the finding is about, in N-Triples syntax."""
    rule: str | None
    """The shape constraint or OWL 2 RL rule that found it, such as `cax-dw`."""
    involved_triples: tuple[InvolvedTriple, ...]


@dataclass(frozen=True, slots=True)
class RuleSet:
    """What a reasoning check ran, as the engine names it: a pass means none of these rules
    found anything, which is no more than the rules can show."""

    name: str
    """Such as `OWL 2 RL subset`."""
    rules: tuple[str, ...]
    """Each rule's name, such as `cax-dw`."""


@dataclass(frozen=True, slots=True)
class ClassifiedOntology:
    """What an OWL 2 DL answer is decided for: the ontology as read, never more (ADR-0049
    decision 7). Instance data, shapes, test data and context graphs are never classified."""

    sources: tuple[str, ...]
    """The model and held sources classified, by `RdfGraphSource.name`."""
    left_out: tuple[str, ...] = ()
    """What the OWL 2 DL engines left out, in the engine's words; where the answer still
    claims completeness, another procedure answered past it (NRESE's `outside_profile`)."""


@dataclass(frozen=True, slots=True)
class CheckResult:
    check_id: str
    kind: CheckKind
    status: CheckStatus
    summary: str
    cannot_run_reason: CannotRunReason | None
    findings: tuple[CheckFinding, ...]
    """At most the engine's listing limit; `finding_count` counts them all."""
    finding_count: int
    solution_count: int | None
    """For competency questions that ran: how many solutions (or triples) the query gave; an
    `ASK` without an expected answer gives 1 for true, 0 for false."""
    rule_set: RuleSet | None = None
    """For a consistency or unsatisfiable-classes check that ran: the rules it ran."""
    title: str | None = None
    """What the check is, in words: a competency question's text (H-01), a shapes item's
    or test data's name. `None` for the engine's own checks, which their kind names."""
    violation_count: int | None = None
    """For a check that ran to the end: how many of its findings are violations, all of them
    where `findings` is cut, so a review can compare a head with its base (reviews.md R-3).
    `None` where unknown."""
    classified: ClassifiedOntology | None = None
    """For an OWL 2 DL check: the ontology its answer holds for."""


@dataclass(frozen=True, slots=True)
class CheckReport:
    engine: str
    """The engine and its library versions, so a report says what produced it."""
    asserted_triple_count: int
    inferred_triple_count: int | None
    """Triples after OWL 2 RL closure, if any check needed it."""
    results: tuple[CheckResult, ...]

    @property
    def status(self) -> CheckStatus:
        """See `overall_status`."""
        return overall_status(result.status for result in self.results)


def overall_status(statuses: Iterable[CheckStatus]) -> CheckStatus:
    """`FAILED` if any check failed, else `CANNOT_RUN` if any could not, else `PASSED` if
    any passed or none was asked, else `NOT_CHECKED`: questions alone never make a pass."""
    present = frozenset(statuses)
    for status in (CheckStatus.FAILED, CheckStatus.CANNOT_RUN, CheckStatus.PASSED):
        if status in present:
            return status
    return CheckStatus.NOT_CHECKED if present else CheckStatus.PASSED


class ClaimKind(StrEnum):
    """What a statement of instance data claims about its passage (R6, WI-9.4: extraction is
    not interpretation). Module B's instance-data check refuses an interpretive statement
    before acceptance."""

    EXPLICIT = "explicit"
    """The passage states it. A statement that names no kind claims this."""
    INTERPRETIVE = "interpretive"
    """It goes beyond what the passage states: shown, never accepted."""
    UNRESOLVED = "unresolved"
    """The passage may say it, but is ambiguous: accepted, and kept marked."""


def is_explicit_claim(claim: ClaimKind) -> bool:
    """The default a stored statement leaves out, so data stored before R6 keeps its bytes."""
    return claim is ClaimKind.EXPLICIT


_ACCEPTANCE_BLOCKING_KINDS: Final = frozenset(
    {CheckKind.CONSISTENCY, CheckKind.SHAPES, CheckKind.RUN}
)
"""What a candidate's acceptance waits on: a logical inconsistency blocks (WI-8.3), SHACL is
the main gate, and a run refused as a whole checked nothing. Questions never block, and the
data model's own unsatisfiable classes are shown but block no data, as at a merge (R-3)."""


@dataclass(frozen=True, slots=True)
class AcceptanceGate:
    """What a candidate's check report says about accepting it (E3; WI-8.2, WI-8.3)."""

    status: CheckStatus
    """`PASSED`, `FAILED` or `CANNOT_RUN`; never `NOT_CHECKED`."""
    blocking: tuple[CheckResult, ...]
    """The results that failed or could not run among those acceptance waits on, in report
    order."""
    reasoning_missing: bool
    """The report lacks the consistency result: nothing showed the candidate consistent."""


def acceptance_gate(report: CheckReport) -> AcceptanceGate:
    """`FAILED` if the reasoning found a contradiction or a shapes check a violation; else
    `CANNOT_RUN` if one of those could not run or the consistency result is missing, so a
    report that never reasoned never passes; else `PASSED`."""
    blocking = tuple(
        result
        for result in report.results
        if result.kind in _ACCEPTANCE_BLOCKING_KINDS
        and result.status in {CheckStatus.FAILED, CheckStatus.CANNOT_RUN}
    )
    missing = all(result.check_id != CONSISTENCY_CHECK_ID for result in report.results)
    if any(result.status is CheckStatus.FAILED for result in blocking):
        status = CheckStatus.FAILED
    elif blocking or missing:
        status = CheckStatus.CANNOT_RUN
    else:
        status = CheckStatus.PASSED
    return AcceptanceGate(status=status, blocking=blocking, reasoning_missing=missing)


class QuestionAnswer(StrEnum):
    """What a competency question asked without its expected answer found in the data: how
    far that data answers it, which informs and never gates."""

    ANSWERED = "answered"
    UNANSWERED = "unanswered"
    NOT_RUNNABLE = "not_runnable"
    """It has no query yet, or its query could not run."""


def question_answer(result: CheckResult) -> QuestionAnswer:
    """A question's result asked without an expected answer, by its solution count."""
    if result.status is CheckStatus.CANNOT_RUN or result.solution_count is None:
        return QuestionAnswer.NOT_RUNNABLE
    return QuestionAnswer.ANSWERED if result.solution_count else QuestionAnswer.UNANSWERED


@dataclass(frozen=True, slots=True)
class MaterialisedGraph:
    """A graph with its closure written in as ordinary triples: an ontology release's full
    artefact (V14, after ODK's `full`)."""

    turtle: bytes
    engine: str
    """The engine, its reasoning profile and library versions, as a report's `engine`."""
    asserted_triple_count: int
    inferred_triple_count: int
    """Triples after closure, the asserted ones included."""


@dataclass(frozen=True, slots=True)
class DerivedGraph:
    """What follows from recorded data (DR-2): N-Triples of the closure's triples that are
    neither recorded nor about the data model alone, sorted, so equal inputs give equal
    bytes; or, when it could not be built, why (`problem`) and nothing else."""

    n_triples: bytes
    problem: str | None = None


class CheckEngine(Protocol):
    """Runs checks. Content problems are results; only a malformed request raises."""

    async def run_checks(self, request: CheckRequest) -> CheckReport: ...

    async def materialise(self, source: RdfGraphSource) -> MaterialisedGraph:
        """`source` with the closure the checks reason on, bookkeeping triples left out as
        the checks leave them out; `CheckCannotRun`'s reasons as `DmwError` if it can't be
        built."""
        ...

    async def derive(
        self,
        model: tuple[RdfGraphSource, ...],
        data: tuple[RdfGraphSource, ...],
        rules: tuple[DerivationRule, ...],
    ) -> DerivedGraph:
        """The derived graph of `data` under `model` and `rules` (DR-2): what the checks'
        closure holds beyond the recorded triples, rebuilt on every call and never stored;
        why it could not be built otherwise."""
        ...
