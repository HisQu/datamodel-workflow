"""RG's date records, checked as an extraction's instance data is checked (instance_data.py):
RG's model with the data as its only data, every shape on the OWL 2 RL closure.

RG's modelling conventions, rule 2.9: "The date at the end of a regest is stored once, on the
regest, as a date record: `fcx:dateRecord` to a `time:GeneralDateTimeDescription` with
`fcx:originalExpression` (the date exactly as written), `fcx:dateRole` …, `time:hasTRS
fcx:julianCalendar` and only the components the expression gives (`time:year`, `time:month`,
`time:day`), never filled in. RG dates are Julian, so never `fcx:statedDate`."

Two demo Runs on one entry (3 Nov) wrote a record with its expression only, and a
`fcx:statedDate`, and both passed every check. RG's sample (RG_data `b5b325e8`, 696 regests)
has 2 regests whose date gives a day and month but no year, so a missing year warns, never
fails. The fictional data below has the forms those Runs wrote; Daniel Motz's worked vitae are
the seed's own files. No RG text is in this file.
"""

from __future__ import annotations

import asyncio
import json
import tempfile
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.project.check_requests import version_checks
from dmw.content.project.item_contents import CheckedGraph
from dmw.data import build_check_engine
from dmw.kernel.checks import CheckKind, FindingSeverity, InferenceMode, RdfGraphSource
from tests.content.conftest import settings_for
from tests.seed.seed_checks import SEEDS, checked_items
from tests.support import clear_dmw_environment

if TYPE_CHECKING:
    from dmw.kernel.checks import CheckReport, CheckRequest

DATE_SHAPES: Final = "01a1a34f-f542-7176-badf-77addabc4d12"
"""The item "RG date records" (`seed/rg/items/shapes/rg-date-records.ttl`)."""
WORKED_VITAE: Final = (
    *sorted((SEEDS / "rg" / "rg-derived" / "items" / "few-shot-examples").glob("*.json")),
    *sorted(
        (SEEDS / "rg" / "rg-derived" / "rg-demo-examples" / "items" / "few-shot-examples").glob(
            "*.json"
        )
    ),
)
"""Daniel's four mockup vitae and the three his demo shows: every RG example a check reads."""
DATA: Final = "https://hisqu.de/data/"
FICTIONAL_DATES: Final = """
@prefix fcx: <https://hisqu.de/fcx#> .
@prefix rgd: <https://hisqu.de/data/> .
@prefix rgo: <https://hisqu.de/rgo#> .
@prefix time: <http://www.w3.org/2006/time#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

rgd:expression-only a rgo:Regesta ; fcx:dateRecord rgd:expression-only-date .
rgd:expression-only-date fcx:originalExpression "3 mai. 1411" .

rgd:stated-date a rgo:Regesta ; fcx:statedDate "1411-05-03" .

rgd:no-calendar a rgo:Regesta ; fcx:dateRecord rgd:no-calendar-date .
rgd:no-calendar-date fcx:originalExpression "3 mai. 1411" ;
    time:year "1411"^^time:generalYear ; time:month "--05"^^time:generalMonth ;
    time:day "---03"^^time:generalDay .

rgd:gregorian-year a rgo:Regesta ; fcx:dateRecord rgd:gregorian-year-date .
rgd:gregorian-year-date fcx:originalExpression "1411" ; time:hasTRS fcx:julianCalendar ;
    time:year "1411"^^xsd:gYear .

rgd:no-expression a rgo:Regesta ; fcx:dateRecord rgd:no-expression-date .
rgd:no-expression-date time:hasTRS fcx:julianCalendar ; time:year "1411"^^time:generalYear .

rgd:no-year a rgo:Regesta ; fcx:dateRecord rgd:no-year-date .
rgd:no-year-date fcx:originalExpression "22. oct." ; fcx:dateRole rgo:terminal-date ;
    time:hasTRS fcx:julianCalendar ;
    time:month "--10"^^time:generalMonth ; time:day "---22"^^time:generalDay .

rgd:year-dropped a rgo:Regesta ; fcx:dateRecord rgd:year-dropped-date .
rgd:year-dropped-date fcx:originalExpression "3 mai. 1411" ; fcx:dateRole rgo:terminal-date ;
    time:hasTRS fcx:julianCalendar ;
    time:month "--05"^^time:generalMonth ; time:day "---03"^^time:generalDay .

rgd:month-dropped a rgo:Regesta ; fcx:dateRecord rgd:month-dropped-date .
rgd:month-dropped-date fcx:originalExpression "3 mai. 1411" ; fcx:dateRole rgo:terminal-date ;
    time:hasTRS fcx:julianCalendar ;
    time:year "1411"^^time:generalYear ; time:day "---03"^^time:generalDay .

rgd:day-dropped a rgo:Regesta ; fcx:dateRecord rgd:day-dropped-date .
rgd:day-dropped-date fcx:originalExpression "3. mai. 1411" ; fcx:dateRole rgo:terminal-date ;
    time:hasTRS fcx:julianCalendar ;
    time:year "1411"^^time:generalYear ; time:month "--05"^^time:generalMonth .

rgd:short-year-dropped a rgo:Regesta ; fcx:dateRecord rgd:short-year-dropped-date .
rgd:short-year-dropped-date fcx:originalExpression "21. nov. 69" ;
    fcx:dateRole rgo:expedition-date ; time:hasTRS fcx:julianCalendar ;
    time:month "--11"^^time:generalMonth ; time:day "---21"^^time:generalDay .

rgd:two-days-day-dropped a rgo:Regesta ; fcx:dateRecord rgd:two-days-day-dropped-date .
rgd:two-days-day-dropped-date fcx:originalExpression "21 (26) iul. 1414" ;
    fcx:dateRole rgo:terminal-date ; time:hasTRS fcx:julianCalendar ;
    time:year "1414"^^time:generalYear ; time:month "--07"^^time:generalMonth .

rgd:no-role a rgo:Regesta ; fcx:dateRecord rgd:no-role-date .
rgd:no-role-date fcx:originalExpression "3 mai. 1411" ; time:hasTRS fcx:julianCalendar ;
    time:year "1411"^^time:generalYear ; time:month "--05"^^time:generalMonth ;
    time:day "---03"^^time:generalDay .

rgd:two-days a rgo:Regesta ; fcx:dateRecord rgd:two-days-date .
rgd:two-days-date fcx:originalExpression "21 (26) iul. 1414" ; fcx:dateRole rgo:terminal-date ;
    time:hasTRS fcx:julianCalendar ; time:year "1414"^^time:generalYear ;
    time:month "--07"^^time:generalMonth ; time:day "---21"^^time:generalDay .

rgd:month-precision a rgo:Regesta ; fcx:dateRecord rgd:month-precision-date .
rgd:month-precision-date fcx:originalExpression "<oct. 1411>" ; fcx:dateRole rgo:terminal-date ;
    time:hasTRS fcx:julianCalendar ; time:unitType time:unitMonth ;
    time:year "1411"^^time:generalYear ; time:month "--10"^^time:generalMonth .

rgd:undated a rgo:Regesta .
"""


def _vita(path: Path) -> str:
    """An example's name with its seed folder: the demo and the mockups share two vitae."""
    return f"{path.parents[2].name}/{path.stem}"


def _instance_data_requests(graphs: dict[str, bytes]) -> dict[str, CheckRequest]:
    """RG's model request with each graph as its only data, as an extraction's check builds it:
    every shape on the closure, no questions, no test data."""
    library = version_checks(checked_items("library")).graph_checks(CheckedGraph.MODEL)
    model = version_checks(checked_items("rg")).model_request(library_checks=library)
    return {
        name: replace(
            model,
            data=(RdfGraphSource(name="instance data", turtle=turtle),),
            shapes_checks=tuple(
                replace(check, inference=InferenceMode.OWL_2_RL) for check in model.shapes_checks
            ),
            competency_question_checks=(),
            test_data_checks=(),
            run_consistency_checks=True,
        )
        for name, turtle in graphs.items()
    }


def _reports(graphs: dict[str, bytes]) -> dict[str, CheckReport]:
    requests = _instance_data_requests(graphs)

    async def run(folder: Path) -> dict[str, CheckReport]:
        engine = build_check_engine(settings_for(folder).data.checks)
        engine.start()
        try:
            return {name: await engine.run_checks(request) for name, request in requests.items()}
        finally:
            await engine.stop()

    with tempfile.TemporaryDirectory() as folder:
        return asyncio.run(run(Path(folder)))


# One worker checks the date records for all of them; spread, each ran them (48 s).
pytestmark = pytest.mark.xdist_group("rg_date_records")


@pytest.fixture(scope="module")
def reports() -> dict[str, CheckReport]:
    # Module scope runs before the autouse `isolated_environment`, so it keeps the
    # environment out itself.
    graphs = {"fictional dates": FICTIONAL_DATES.encode()} | {
        _vita(path): json.loads(path.read_text(encoding="utf-8"))["output_turtle"].encode()
        for path in WORKED_VITAE
    }
    with pytest.MonkeyPatch.context() as monkeypatch:
        clear_dmw_environment(monkeypatch)
        return _reports(graphs)


def _date_findings(report: CheckReport) -> dict[str, set[FindingSeverity]]:
    """The date shapes' findings by focus node (`rgd:` names), each with its severities."""
    [result] = [
        result
        for result in report.results
        if result.kind is CheckKind.SHAPES and result.check_id.startswith(DATE_SHAPES)
    ]
    findings: dict[str, set[FindingSeverity]] = {}
    for finding in result.findings:
        focus = (finding.focus or "").strip("<>").removeprefix(DATA)
        findings.setdefault(focus, set()).add(finding.severity)
    return findings


def _violation_messages(report: CheckReport) -> dict[str, set[str]]:
    """The date shapes' violation messages by focus node (`rgd:` names)."""
    messages: dict[str, set[str]] = {}
    for result in report.results:
        if result.kind is CheckKind.SHAPES and result.check_id.startswith(DATE_SHAPES):
            for finding in result.findings:
                if finding.severity is FindingSeverity.VIOLATION:
                    focus = (finding.focus or "").strip("<>").removeprefix(DATA)
                    messages.setdefault(focus, set()).add(finding.message)
    return messages


def test_a_date_written_without_its_parts_or_as_a_stated_date_fails(
    reports: dict[str, CheckReport],
) -> None:
    # Spec: rule 2.9; the two dateless demo Runs' forms (expression only; fcx:statedDate).
    findings = _date_findings(reports["fictional dates"])
    violation, warning = FindingSeverity.VIOLATION, FindingSeverity.WARNING
    assert findings == {
        "expression-only-date": {violation, warning},
        "stated-date": {violation, warning},
        "no-calendar-date": {violation},
        "gregorian-year-date": {violation},
        "no-expression-date": {violation},
        "no-year-date": {warning},
        "year-dropped-date": {violation, warning},
        "month-dropped-date": {violation},
        "day-dropped-date": {violation},
        "short-year-dropped-date": {violation, warning},
        "two-days-day-dropped-date": {violation},
        "no-role-date": {violation},
        "undated": {warning},
    }


def test_a_part_the_date_gives_is_never_dropped(reports: dict[str, CheckReport]) -> None:
    # Spec: rule 2.9 "only the components the expression gives (time:year, time:month,
    # time:day), never filled in", and with the date record its fcx:dateRole. A part the
    # expression gives is required: "3 mai. 1411" has its year, its month and its day.
    violations = _violation_messages(reports["fictional dates"])
    assert [m for m in violations["year-dropped-date"] if "year" in m] != []
    assert [m for m in violations["month-dropped-date"] if "month" in m] != []
    assert [m for m in violations["day-dropped-date"] if "day" in m] != []
    # Sol r2: Daniel's RG IX 00185 writes "21. nov. 69", a year after the month in two digits;
    # RG III 01482 writes "21 (26) iul. 1414", a day with its alternative.
    assert [m for m in violations["short-year-dropped-date"] if "year" in m] != []
    assert [m for m in violations["two-days-day-dropped-date"] if "day" in m] != []
    assert [m for m in violations["no-role-date"] if "fcx:dateRole" in m] != []


def test_a_partial_date_gives_only_the_parts_its_expression_gives(
    reports: dict[str, CheckReport],
) -> None:
    # Spec: rule 2.9 "only the components the expression gives … never filled in"; FCX
    # fcx:dateRecord "Unknown components are absent (month precision: no time:day)".
    findings = _date_findings(reports["fictional dates"])
    assert "month-precision" not in findings
    assert "month-precision-date" not in findings
    assert "two-days-date" not in findings, "'21 (26) iul.' gives two days: one record each"
    assert findings["no-year-date"] == {FindingSeverity.WARNING}, "a date without a year warns"


@pytest.mark.parametrize("vita", [_vita(path) for path in WORKED_VITAE])
def test_every_worked_vita_of_rg_conforms_to_the_date_shapes(
    reports: dict[str, CheckReport], vita: str
) -> None:
    # Spec: every RG example is data in RG's checks (reviews.md R-6): a shape they break
    # would fail every RG change set. Daniel's records give calendar, year and expression.
    assert _date_findings(reports[vita]) == {}
    violations = [
        finding.message
        for result in reports[vita].results
        if result.kind is CheckKind.SHAPES
        for finding in result.findings
        if finding.severity is FindingSeverity.VIOLATION
    ]
    assert violations == []
