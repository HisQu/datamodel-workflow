"""The DMW process ontology project holds PROV-O and P-Plan because its process ontology imports
them (package held-imports, built provisionally, awaiting acceptance; the orchestrator's brief
of 10 Dec): they are reasoned on and never checked, so the project's quality shapes and
questions judge only DMW's own statements, and CQ-06 still finds one that redefines a PROV
term. "Held" is decided from the stored pins: an import from another repository than its
importer's. RG's modules all come from one repository and import each other, so RG holds
none. Fictional statements only."""

from __future__ import annotations

import asyncio
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final

from dmw.content.project.check_requests import version_checks
from dmw.content.project.item_contents import CheckedGraph
from dmw.data import build_check_engine
from dmw.kernel.checks import CheckRequest, CheckStatus
from tests.content.conftest import settings_for
from tests.seed.seed_checks import checked_items, pinned_repositories

if TYPE_CHECKING:
    from dmw.content.project.check_requests import CheckedItemFile, VersionChecks
    from dmw.kernel.checks import CheckReport

SEED: Final = "dmw-process-ontology"
PROCESS_MODULE: Final = "01a1812f-c444-7725-a8a7-438cab785b4b"
PROV_O: Final = "01a25f84-69e7-727a-b1ca-c7736ef0bca6"
P_PLAN: Final = "01a25f84-69e8-7672-a95f-052c1a9e9af2"
SKOS: Final = "01a25ff2-c0da-706d-89b2-10256606a3de"
"""Held unpinned: its file has no Git source, and the modules that import it are pinned."""
CQ_06: Final = "01a18132-adb8-7616-8db8-d2c167d891cd"
QUALITY_PROFILE: Final = "01a18142-9ee5-76dd-84e5-84bc812f196a"
REDEFINITION: Final = (
    b"\n<http://www.w3.org/ns/prov#Plan> "
    b"<http://www.w3.org/2000/01/rdf-schema#subClassOf> "
    b"<http://www.w3.org/ns/prov#Activity> .\n"
)


def _held(checks: VersionChecks) -> set[str]:
    return {source.name.split("@", 1)[0] for source in checks.held}


def _report(items: list[CheckedItemFile]) -> CheckReport:
    """CQ-06 and the library's quality profile on the project's model, as a change set asks."""
    checks = version_checks(items, pinned_repositories(SEED))
    library = version_checks(checked_items("library")).graph_checks(CheckedGraph.MODEL)
    request = CheckRequest(
        model=checks.model,
        data=(),
        shapes_checks=tuple(
            check for check in library.shapes_checks if check.check_id.startswith(QUALITY_PROFILE)
        ),
        competency_question_checks=tuple(
            check
            for check in checks.question_checks[CheckedGraph.MODEL]
            if check.check_id.startswith(CQ_06)
        ),
        run_consistency_checks=False,
        held=checks.held,
    )

    async def run(folder: Path) -> CheckReport:
        engine = build_check_engine(settings_for(folder).data.checks)
        engine.start()
        try:
            return await engine.run_checks(request)
        finally:
            await engine.stop()

    with tempfile.TemporaryDirectory(prefix="dmw-held-") as folder:
        return asyncio.run(run(Path(folder)))


def test_the_project_holds_what_its_process_ontology_imports_and_rg_holds_nothing() -> None:
    ontology = version_checks(checked_items(SEED), pinned_repositories(SEED))
    rg = version_checks(checked_items("rg"), pinned_repositories("rg"))

    assert _held(ontology) == {PROV_O, P_PLAN, SKOS}
    assert PROCESS_MODULE in {source.name.split("@", 1)[0] for source in ontology.model}
    assert _held(rg) == set()


def test_the_held_vocabularies_are_never_judged_by_the_projects_checks() -> None:
    # Spec: PROV-O's own prov:todo has no label and PROV-O and P-Plan state many things about
    # their own terms; held, neither QP-1 nor CQ-06 reads them, and QP-13 finds both held.
    report = _report(checked_items(SEED))

    assert [(result.status, result.findings) for result in report.results] == [
        (CheckStatus.PASSED, ())
    ] * 2


def test_cq_06_still_finds_a_dmw_statement_that_redefines_a_prov_term() -> None:
    items = [
        replace(item, content=item.content + REDEFINITION)
        if str(item.item_id) == PROCESS_MODULE
        else item
        for item in checked_items(SEED)
    ]

    report = _report(items)

    (question,) = (result for result in report.results if result.check_id.startswith(CQ_06))
    assert question.status is CheckStatus.FAILED
    assert any("http://www.w3.org/ns/prov#Plan" in finding.message for finding in question.findings)
