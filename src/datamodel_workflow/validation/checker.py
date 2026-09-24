"""One offline checker for workers, local files and later publisher adapters."""

from __future__ import annotations

import json
from dataclasses import asdict, replace

from rdflib import Graph

from ..datamodel_snapshots.models import SnapshotManifest
from .cq import evaluate_cq
from .derive import derive_shape_suggestions
from .graph_policy import named_subclass_links
from .identity import report_identity, tool_versions
from .models import (
    CompetencyQuestion,
    ContentInput,
    RegressionResult,
    SectionResult,
    ValidationInput,
    ValidationReport,
)
from .rdf import (
    check_shape_union,
    coverage_result,
    data_schema_references,
    load_graphs,
    parse_rdf,
    vocabulary_result,
)
from .shacl import check_shacl


def _reference_module_ids(manifest: SnapshotManifest, value: ValidationInput) -> set[str]:
    """Entrypoint modules plus explicitly edited candidate TBoxes."""
    return set(manifest.root_module_ids) | {
        module.module_id for module in manifest.modules
        if module.tbox.path in value.candidate_owned_paths
    }


def pinned_cq_catalogue_issue(
    module_id: str, source: ContentInput, cqs: tuple[CompetencyQuestion, ...],
) -> str | None:
    """Compare submitted CQ records with exact pinned module catalogue bytes."""
    try:
        raw = json.loads(source.content.decode("utf-8"))
        expected = json.loads(json.dumps([
            asdict(cq) for cq in cqs if cq.module_id == module_id
        ]))
    except (UnicodeError, ValueError, TypeError):
        return f"{module_id}: pinned CQ catalogue is not valid JSON"
    if (
        not isinstance(raw, dict)
        or set(raw) != {"schema_version", "module_id", "cqs"}
        or type(raw["schema_version"]) is not int
        or raw["schema_version"] != 1
        or raw["module_id"] != module_id
        or raw["cqs"] != expected
    ):
        return f"{module_id}: submitted CQs differ from pinned catalogue"
    return None


def _catalogue(value: ValidationInput, coverage: SectionResult) -> SectionResult:
    issues = list(coverage.issues)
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
    for fixture in value.accepted_examples:
        if not fixture.fixture_id.strip() or not fixture.reviewed_revision.strip():
            issues.append("accepted example lacks identity or review revision")
        for cq_id, expected in fixture.expected_by_cq.items():
            if (
                cq_id not in {cq.cq_id for cq in value.cqs}
                or not expected.reviewed_revision
            ):
                issues.append(
                    f"{fixture.fixture_id}: invalid reviewed CQ expectation {cq_id}"
                )
        if value.policy.require_reviewed:
            for cq in value.cqs:
                if (
                    cq.scope == value.policy.scope
                    and cq.not_applicable_reason is None
                    and cq.cq_id not in fixture.expected_by_cq
                ):
                    issues.append(
                        f"{fixture.fixture_id}: missing applicable reviewed outcome for {cq.cq_id}"
                    )
    if value.manifest_json is not None:
        manifest = SnapshotManifest.model_validate_json(value.manifest_json)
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


def run_check(value: ValidationInput) -> ValidationReport:
    """Verify exact bytes; then run bounded asserted-data SHACL and CQ checks.

    No graph imports, app startup, database, provider, network, or auto-approval.
    A caller supplies the WP4 closure hash and every exact local artifact byte.
    """
    versions = tool_versions()
    report_sha256, hashes = report_identity(value, versions)
    policy = value.policy
    if policy.inference != "none":
        raise ValueError("only asserted-data inference='none' is supported")
    if policy.max_seconds <= 0 or policy.max_results <= 0 or policy.max_triples <= 0:
        raise ValueError("validation limits must be positive")

    robot = SectionResult(
        "unavailable" if policy.require_robot else "skipped",
        "required ROBOT adapter not configured"
        if policy.require_robot
        else "optional ROBOT adapter not configured",
    )
    shape_union = check_shape_union(value)
    if shape_union is not None and shape_union.status != "passed":
        skipped = SectionResult("skipped", "candidate SHACL source union failed")
        return ValidationReport(
            report_sha256, hashes,
            skipped, skipped, shape_union, skipped, skipped,
            (), robot, tool_versions=versions,
        )
    try:
        tbox, abox, shapes = load_graphs(value)
    except ValueError as exc:
        failed = SectionResult("failed", str(exc))
        skipped = SectionResult("skipped", "RDF syntax check failed")
        return ValidationReport(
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
        )

    shape_syntax, shacl = check_shacl(abox, tbox, shapes, policy)
    suggestions, unsupported = derive_shape_suggestions(tbox)
    # CQs may use the explicit named-class hierarchy, but ontology examples
    # must never supply instance assertions or candidate evidence.
    schema_links = named_subclass_links(tbox)
    data = (abox + schema_links).serialize(format="nt")
    cq_results = []
    references: set[str] = set()
    for cq in value.cqs:
        result, cq_refs = evaluate_cq(cq, data, policy)
        cq_results.append(result)
        references.update(cq_refs)
    regressions: list[RegressionResult] = []
    for fixture in value.accepted_examples:
        try:
            fixture_graph = parse_rdf(fixture.abox, policy.max_triples)
        except ValueError as exc:
            regressions.append(
                RegressionResult(
                    fixture.fixture_id,
                    SectionResult("failed", str(exc)),
                    (),
                )
            )
            continue
        references.update(data_schema_references(fixture_graph))
        _, fixture_shacl = check_shacl(fixture_graph, tbox, shapes, policy)
        fixture_data = (fixture_graph + schema_links).serialize(format="nt")
        fixture_results = tuple(
            evaluate_cq(
                replace(cq, expected=fixture.expected_by_cq.get(cq.cq_id)),
                fixture_data,
                policy,
            )[0]
            for cq in value.cqs
            if cq.cq_id in fixture.expected_by_cq
        )
        regressions.append(
            RegressionResult(fixture.fixture_id, fixture_shacl, fixture_results)
        )
    coverage = coverage_result(value, tbox, shapes)
    reference_tbox: Graph | None = None
    if value.manifest_json is not None:
        manifest = SnapshotManifest.model_validate_json(value.manifest_json)
        reference_ids = _reference_module_ids(manifest, value)
        root_paths = {
            module.tbox.path for module in manifest.modules
            if module.module_id in reference_ids
        }
        reference_tbox = Graph()
        for module in value.modules:
            if module.path in root_paths:
                reference_tbox += parse_rdf(module, policy.max_triples)
    vocabulary = vocabulary_result(
        tbox, abox, shapes, references, reference_tbox=reference_tbox,
    )
    if value.manifest_json is not None and vocabulary.status == "failed":
        manifest = SnapshotManifest.model_validate_json(value.manifest_json)
        if manifest.linked_data is not None:
            missing = set(vocabulary.issues)
            diagnostics = tuple(
                f"{item.iri}: Linked Data {item.status}: {item.detail}"
                for item in manifest.linked_data.resolutions
                if item.kind == "term" and item.status != "resolved" and item.iri in missing
            )
            vocabulary = SectionResult(
                "failed", "schema definitions absent from frozen closure",
                vocabulary.issues + diagnostics,
            )
    return ValidationReport(
        report_sha256,
        hashes,
        SectionResult("passed", "pinned RDF inputs parsed within limits"),
        vocabulary,
        shape_syntax,
        shacl,
        _catalogue(value, coverage),
        tuple(cq_results),
        robot,
        tuple(regressions),
        tool_versions=versions,
        shape_suggestions=suggestions,
        unsupported_derivations=unsupported,
    )
