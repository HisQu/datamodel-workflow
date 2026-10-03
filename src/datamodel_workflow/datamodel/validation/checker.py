"""One offline contract checker shared by workers, local files and publication."""

from __future__ import annotations

from datamodel_workflow.core.execution import BoundedExecutor

from dataclasses import asdict, replace

from rdflib import Graph

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest
from datamodel_workflow.rdf.graphs import (
    RdfParseError,
    data_schema_references,
    parse_rdf,
)
from datamodel_workflow.datamodel.validation.catalogue import (
    decode_cq_rows,
    pinned_cq_catalogue_issue,
)
from datamodel_workflow.datamodel.validation.cq import evaluate_cq
from datamodel_workflow.datamodel.validation.derive import derive_shape_suggestions
from datamodel_workflow.datamodel.validation.graph_policy import named_subclass_links
from datamodel_workflow.datamodel.validation.identity import (
    report_identity,
    tool_versions,
)
from datamodel_workflow.datamodel.validation.models import (
    RegressionResult,
    SectionResult,
    ValidationInput,
    DatasetCheckReport,
    applicable_cqs,
    validated_policy,
)
from datamodel_workflow.datamodel.validation.rdf import (
    check_shape_union,
    coverage_result,
    load_graphs,
    vocabulary_result,
)
from datamodel_workflow.datamodel.validation.shacl import (
    check_shacl,
    check_shacl_evaluation,
)
from datamodel_workflow.datamodel.validation.store_execution import (
    StoreSelection,
    select_store_execution,
)


def _reference_module_ids(
    manifest: SnapshotManifest, value: ValidationInput
) -> set[str]:
    """Entrypoint modules plus explicitly edited candidate TBoxes."""
    return set(manifest.root_module_ids) | {
        module.module_id
        for module in manifest.modules
        if module.tbox.path in value.candidate_owned_paths
    }


def _cq_metadata_issues(value: ValidationInput) -> list[str]:
    issues: list[str] = []
    for cq in value.cqs:
        if not all(
            (
                cq.cq_id.strip(),
                cq.question.strip(),
                cq.origin.strip(),
                cq.revision.strip(),
                cq.module_id.strip(),
            )
        ):
            issues.append(
                f"{cq.cq_id or '<missing id>'}: missing identity, origin or revision"
            )
        if cq.expected is not None and not cq.query:
            issues.append(f"{cq.cq_id}: expected answer without an executable query")
        if cq.not_applicable_reason is not None and cq.expected is not None:
            issues.append(f"{cq.cq_id}: not-applicable and expected answer conflict")
        if value.policy.require_reviewed and not cq.reviewed_revision:
            issues.append(f"{cq.cq_id}: catalogue entry has no review revision")
    return issues


def _review_policy_issues(value: ValidationInput) -> list[str]:
    issues: list[str] = []
    if value.policy.require_reviewed and not value.owned_terms:
        issues.append("release policy needs an explicit owned-term coverage inventory")
    if value.policy.require_reviewed and value.manifest_json is None:
        issues.append("release policy needs the verified WP4 snapshot manifest")
    if value.policy.require_reviewed and value.shapes is None:
        issues.append("release policy needs exact pinned SHACL bytes")
    if (
        value.shapes is not None
        and value.policy.require_reviewed
        and not (value.shapes_origin and value.shapes_review_revision)
    ):
        issues.append("released shapes need origin and review revision")
    return issues


def _current_sample_issues(value: ValidationInput) -> list[str]:
    issues: list[str] = []
    if value.current_sample_expectations is not None:
        required = {cq.cq_id for cq in applicable_cqs(value)}
        supplied = set(value.current_sample_expectations)
        if value.policy.require_reviewed:
            for cq_id in sorted(required - supplied):
                issues.append(f"{cq_id}: missing reviewed current-sample outcome")
        for cq_id in sorted(supplied - required):
            issues.append(f"{cq_id}: current-sample outcome is not applicable")
        for cq_id, expected in value.current_sample_expectations.items():
            if not expected.reviewed_revision.strip():
                issues.append(f"{cq_id}: current-sample outcome lacks review revision")
    return issues


def _reviewed_sample_issues(value: ValidationInput) -> list[str]:
    issues = _current_sample_issues(value)
    cq_ids = {cq.cq_id for cq in value.cqs}
    for fixture in value.accepted_examples:
        if not fixture.fixture_id.strip() or not fixture.reviewed_revision.strip():
            issues.append("accepted example lacks identity or review revision")
        for cq_id, expected in fixture.expected_by_cq.items():
            if cq_id not in cq_ids or not expected.reviewed_revision:
                issues.append(
                    f"{fixture.fixture_id}: invalid reviewed CQ expectation {cq_id}"
                )
        if value.policy.require_reviewed:
            for cq in applicable_cqs(value):
                if cq.cq_id not in fixture.expected_by_cq:
                    issues.append(
                        f"{fixture.fixture_id}: missing applicable reviewed outcome for {cq.cq_id}"
                    )
    return issues


def _manifest_catalogue_issues(
    value: ValidationInput, manifest: SnapshotManifest
) -> list[str]:
    issues: list[str] = []
    module_by_id = {module.module_id: module for module in manifest.modules}
    reference_ids = _reference_module_ids(manifest, value)
    for module in manifest.modules:
        source = value.cq_catalogues.get(module.module_id)
        if value.policy.require_reviewed and module.module_id in reference_ids:
            roles = {artifact.role for artifact in module.artifacts}
            for required_role in ("shapes", "cqs"):
                if required_role not in roles:
                    issues.append(
                        f"{module.module_id}: released module lacks {required_role} artifact"
                    )
            if sum(artifact.role == "cqs" for artifact in module.artifacts) != 1:
                issues.append(
                    f"{module.module_id}: exactly one pinned CQ catalogue is required"
                )
            if source is None:
                issues.append(
                    f"{module.module_id}: exact pinned CQ catalogue bytes absent"
                )
        if source is not None and value.policy.require_reviewed:
            issue = pinned_cq_catalogue_issue(module.module_id, source, value.cqs)
            if issue is not None:
                issues.append(issue)
        for artifact in module.artifacts:
            if artifact.role in {"shapes", "cqs"} and (
                artifact.source.commit_sha != module.tbox.commit_sha
            ):
                issues.append(
                    f"{module.module_id}: {artifact.role} changed outside module commit"
                )
    for cq in value.cqs:
        owned_module = module_by_id.get(cq.module_id)
        if owned_module is None:
            issues.append(f"{cq.cq_id}: module absent from pinned closure")
        # source_commit_sha is an optional historical origin. The manifest
        # pins the containing catalogue bytes at the release commit.
    return issues


def _catalogue(
    value: ValidationInput,
    coverage: SectionResult,
    manifest: SnapshotManifest | None,
) -> SectionResult:
    issues = list(coverage.issues)
    issues.extend(_cq_metadata_issues(value))
    issues.extend(_review_policy_issues(value))
    issues.extend(_reviewed_sample_issues(value))
    if manifest is not None:
        issues.extend(_manifest_catalogue_issues(value, manifest))
    if issues:
        return SectionResult(
            "failed", "catalogue/coverage consistency failed", tuple(issues)
        )
    if coverage.status == "skipped":
        return SectionResult(
            "skipped", "catalogue traceability checked; coverage inventory absent"
        )
    return SectionResult(
        "passed", "catalogue traceability and owned-term coverage checked"
    )


def _check_regression_fixtures(
    value: ValidationInput,
    tbox: Graph,
    shapes: Graph | None,
    schema_links: Graph,
    *,
    bounded_executor: BoundedExecutor,
) -> tuple[list[RegressionResult], set[str]]:
    """Check reviewed examples and retain their asserted schema references."""
    regressions: list[RegressionResult] = []
    references: set[str] = set()
    policy = value.policy
    for fixture in value.accepted_examples:
        try:
            fixture_graph = parse_rdf(fixture.abox, policy.max_triples)
        except RdfParseError as exc:
            regressions.append(
                RegressionResult(
                    fixture.fixture_id, SectionResult("failed", str(exc)), ()
                ),
            )
            continue
        references.update(data_schema_references(fixture_graph))
        _, fixture_shacl = check_shacl(
            fixture_graph, tbox, shapes, policy, bounded_executor=bounded_executor
        )
        fixture_data = (fixture_graph + schema_links).serialize(format="nt")
        fixture_results = tuple(
            evaluate_cq(
                replace(cq, expected=fixture.expected_by_cq.get(cq.cq_id)),
                fixture_data,
                policy,
                bounded_executor=bounded_executor,
            )[0]
            for cq in value.cqs
            if cq.cq_id in fixture.expected_by_cq
        )
        regressions.append(
            RegressionResult(fixture.fixture_id, fixture_shacl, fixture_results)
        )
    return regressions, references


def _run_check(
    value: ValidationInput,
    *,
    bounded_executor: BoundedExecutor,
    store_selection: StoreSelection | None = None,
) -> tuple[DatasetCheckReport, bool]:
    """Verify exact bytes; then run bounded asserted-data SHACL and CQ checks.

    No graph imports, app startup, database, provider, network, or auto-approval.
    A caller supplies the resolved closure hash and every exact local artifact byte.
    """
    if value.policy.inference != "none":
        raise InvalidRequest(
            "only asserted-data inference='none' is supported",
            code="validation.policy.inference_unsupported",
        )
    validated_policy(value.policy)
    decode_cq_rows(tuple(asdict(cq) for cq in value.cqs))
    versions = tool_versions()
    selected_executor, bounded_executor, versions = select_store_execution(
        value, store_selection, bounded_executor, versions
    )
    report_sha256, hashes = report_identity(value, versions)
    manifest = (
        SnapshotManifest.model_validate_json(value.manifest_json)
        if value.manifest_json is not None
        else None
    )
    policy = value.policy
    if policy.max_seconds <= 0 or policy.max_results <= 0 or policy.max_triples <= 0:
        raise InvalidRequest(
            "validation limits must be positive",
            code="validation.policy.limits_not_positive",
        )

    robot = SectionResult(
        "unavailable" if policy.require_robot else "skipped",
        "required ROBOT adapter not configured"
        if policy.require_robot
        else "optional ROBOT adapter not configured",
    )
    shape_union = check_shape_union(value, bounded_executor=bounded_executor)
    if shape_union is not None and shape_union.status != "passed":
        skipped = SectionResult("skipped", "candidate SHACL source union failed")
        return DatasetCheckReport(
            report_sha256,
            hashes,
            skipped,
            skipped,
            shape_union,
            skipped,
            skipped,
            (),
            robot,
            tool_versions=versions,
        ), False
    try:
        tbox, abox, shapes = load_graphs(value)
    except RdfParseError as exc:
        failed = SectionResult("failed", str(exc))
        skipped = SectionResult("skipped", "RDF syntax check failed")
        return DatasetCheckReport(
            report_sha256,
            hashes,
            failed,
            skipped,
            skipped,
            skipped,
            skipped,
            (),
            robot,
            tool_versions=versions,
        ), False

    if selected_executor is not None:
        selected_executor.check_reasoning()
    shape_syntax, shacl, applicable = check_shacl_evaluation(
        abox, tbox, shapes, policy, bounded_executor=bounded_executor
    )
    suggestions, unsupported = derive_shape_suggestions(tbox)
    # CQs may use the explicit named-class hierarchy, but ontology examples
    # must never supply instance assertions or candidate evidence.
    schema_links = named_subclass_links(tbox)
    data = (abox + schema_links).serialize(format="nt")
    cq_results = []
    references: set[str] = set()
    for cq in value.cqs:
        current_expected = value.current_sample_expectations
        checked_cq = (
            replace(cq, expected=current_expected.get(cq.cq_id))
            if current_expected is not None
            else cq
        )
        result, cq_refs = evaluate_cq(
            checked_cq, data, policy, bounded_executor=bounded_executor
        )
        cq_results.append(result)
        references.update(cq_refs)
    regressions, regression_references = _check_regression_fixtures(
        value, tbox, shapes, schema_links, bounded_executor=bounded_executor
    )
    references.update(regression_references)
    coverage = coverage_result(value, tbox, shapes)
    reference_tbox: Graph | None = None
    if manifest is not None:
        reference_ids = _reference_module_ids(manifest, value)
        root_paths = {
            module.tbox.path
            for module in manifest.modules
            if module.module_id in reference_ids
        }
        reference_tbox = Graph()
        for module in value.modules:
            if module.path in root_paths:
                reference_tbox += parse_rdf(module, policy.max_triples)
    vocabulary = vocabulary_result(
        tbox,
        abox,
        shapes,
        references,
        reference_tbox=reference_tbox,
    )
    if (
        manifest is not None
        and vocabulary.status == "failed"
        and manifest.linked_data is not None
    ):
        missing = set(vocabulary.issues)
        diagnostics = tuple(
            f"{item.iri}: Linked Data {item.status}: {item.detail}"
            for item in manifest.linked_data.resolutions
            if item.kind == "term" and item.status != "resolved" and item.iri in missing
        )
        vocabulary = SectionResult(
            "failed",
            "schema definitions absent from frozen closure",
            vocabulary.issues + diagnostics,
        )
    return DatasetCheckReport(
        report_sha256,
        hashes,
        SectionResult("passed", "pinned RDF inputs parsed within limits"),
        vocabulary,
        shape_syntax,
        shacl,
        _catalogue(value, coverage, manifest),
        tuple(cq_results),
        robot,
        tuple(regressions),
        tool_versions=versions,
        shape_suggestions=suggestions,
        unsupported_derivations=unsupported,
        store_evidence=tuple(selected_executor.evidence) if selected_executor else (),
    ), applicable


def run_check(
    value: ValidationInput,
    *,
    bounded_executor: BoundedExecutor,
    store_selection: StoreSelection | None = None,
) -> DatasetCheckReport:
    """Return the stable shared contract report without draft-only metadata."""
    return _run_check(
        value, bounded_executor=bounded_executor, store_selection=store_selection
    )[0]


def run_check_with_applicability(
    value: ValidationInput,
    *,
    bounded_executor: BoundedExecutor,
    store_selection: StoreSelection | None = None,
) -> tuple[DatasetCheckReport, bool]:
    """Return the same report and current-ABox applicability from one checker run."""
    return _run_check(
        value, bounded_executor=bounded_executor, store_selection=store_selection
    )
