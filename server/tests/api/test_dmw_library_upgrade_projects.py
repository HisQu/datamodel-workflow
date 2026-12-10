"""Spec: a project a person loaded on the previous release keeps working through the upgrade to
this one (ADR-0037 D3, V21; docs/deploy.md D-12): this release's start moves its pin to the
library version it ships, the project stands at the process ontology it ships, its data model
view and its checks still answer, its model checks find what they found before, and a restart
changes nothing.

The project is the repository's own seed, loaded with the previous release's own loader, as on
an installation: "DMW process ontology" (server/seed/dmw-process-ontology), which holds its own
drafts of DMW's ontologies beside the library's core. The previous release runs as itself
(tests/api/previous_release.py). MongoDB; fictional people."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState
from dmw.kernel.checks import OPEN_CHECK_STATUSES
from dmw.kernel.json_forms import readable_json_bytes
from tests.api.previous_release import upgraded_store
from tests.api.shipped_library import _change_sets
from tests.api.test_dmw_library import _latest, _log_in_headers, _open_offers, _pins, _wait_for
from tests.api.test_dmw_library_upgrade import (
    _administrator_with_project,
    _installed,
    _process_ontology,
)
from tests.content.versioning.test_change_set_routes import ADMINISTRATOR_EMAIL, PASSWORD

if TYPE_CHECKING:
    from pathlib import Path

    import httpx2
    from pydantic import JsonValue

PROCESS_ONTOLOGY_PROJECT: Final = "DMW process ontology"
BINDINGS: Final = {
    "DMW process ontology": "DMW process ontology bindings",
    "Fictional RG": "RG bindings",
}
"""Each seed's bindings item, by the project it loads."""
RG_PROJECT: Final = "Fictional RG"
MISSING_IMPORT: Final = "QP-13:"
RG_MISSING_IMPORTS: Final = 5
"""The imports RG's modules name that its data model does not hold (the orchestrator's count,
10 Dec)."""
_RECONCILED_WITHIN_SECONDS: Final = 300.0
"""The pin moves after publication, project by project, each move checked."""
_LIBRARY_LOGGER: Final = "dmw.api.dmw_library"
_PIN_UPDATED: Final = "The DMW library's pin in a project"
_PIN_NOT_KEPT: Final = "The DMW library's pin was not kept in a project"

Finding = tuple[str, str, str, tuple[tuple[str, str, str], ...]]
"""A check result as compared: its section, its title (or kind), its status, and its findings
as (severity, focus, message); never its ID, which names the checked item's version."""


@dataclass(frozen=True, slots=True)
class Standing:
    """What a person sees of a project: what it pins, its checks and its data model view."""

    pins: object
    model: frozenset[Finding]
    process: frozenset[Finding]
    terms: int
    """How many terms its data model view lists."""


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_the_process_ontology_project_upgrades_with_the_library(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with upgraded_store(tmp_path) as store:
        with store.previous() as client:
            administrator, _ = _administrator_with_project(client)
            library = _installed(client, administrator)
            store.load_previous_seed(
                "dmw-process-ontology",
                project=PROCESS_ONTOLOGY_PROJECT,
                email=ADMINISTRATOR_EMAIL,
                password=PASSWORD,
            )
            project = _project_named(client, administrator, PROCESS_ONTOLOGY_PROJECT)
            before = _standing(client, administrator, project, PROCESS_ONTOLOGY_PROJECT)
        assert before.pins == {library: _shipped_before(before)}

        with caplog.at_level(logging.INFO, logger=_LIBRARY_LOGGER), store.candidate() as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            shipped = _latest(client, headers, library)
            _wait_for(
                partial(
                    _pin_moved,
                    client,
                    headers,
                    project,
                    {library: shipped},
                    PROCESS_ONTOLOGY_PROJECT,
                    caplog=caplog,
                ),
                within=_RECONCILED_WITHIN_SECONDS,
                failure=(
                    f"{PROCESS_ONTOLOGY_PROJECT} did not pin {shipped} "
                    f"within {_RECONCILED_WITHIN_SECONDS}s."
                ),
            )
            after = _standing(client, headers, project, PROCESS_ONTOLOGY_PROJECT)
            errors = [r.getMessage() for r in caplog.records if r.levelno >= logging.ERROR]
            offers = _open_offers(client, headers, project)
            assert (after.pins, offers) == ({library: shipped}, []), (after.pins, offers, errors)
            assert _process_ontology(client, project) in {None, UpgradeState.CURRENT}, errors
            assert after.terms > 0
            assert after.model == before.model, _difference(before.model, after.model)
            assert not _failing(after.process), (
                sorted(_failing(after.process)),
                _failing(before.process),
            )
            merged = _change_sets(client, headers, project, "merged")

        with store.candidate() as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            assert _change_sets(client, headers, project, "merged") == merged
            assert _change_sets(client, headers, project, "open") == []


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_an_rg_like_project_finds_what_it_found_before_but_its_missing_imports(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    """RG's processes and data model as the previous release shipped them, without its corpus
    (RG_data is no fleet input), as tests/mvp3/upstream.py loads them. The previous release
    (503443dc5) ran QP-13 with DMW's terms vocabulary in project content (8 warnings: RG's 5
    plus 3 on dmw/terms); this release holds DMW's terms vocabulary, leaving RG's own 5."""
    with upgraded_store(tmp_path) as store:
        _without_corpus(store.server / "seed" / "rg")
        with store.previous() as client:
            administrator, _ = _administrator_with_project(client)
            library = _installed(client, administrator)
            store.load_previous_seed(
                "rg",
                project=RG_PROJECT,
                email=ADMINISTRATOR_EMAIL,
                password=PASSWORD,
                flags=("--without-saved-runs",),
            )
            project = _project_named(client, administrator, RG_PROJECT)
            before = _standing(client, administrator, project, RG_PROJECT)

        with caplog.at_level(logging.INFO, logger=_LIBRARY_LOGGER), store.candidate() as client:
            headers = _log_in_headers(client)
            assert _installed(client, headers) == library
            shipped = _latest(client, headers, library)
            _wait_for(
                partial(
                    _pin_moved,
                    client,
                    headers,
                    project,
                    {library: shipped},
                    RG_PROJECT,
                    caplog=caplog,
                ),
                within=_RECONCILED_WITHIN_SECONDS,
                failure=f"{RG_PROJECT} did not pin {shipped} within {_RECONCILED_WITHIN_SECONDS}s.",
            )
            after = _standing(client, headers, project, RG_PROJECT)
            assert (after.pins, _open_offers(client, headers, project)) == ({library: shipped}, [])

    added = _without_missing_imports(after.model) - _without_missing_imports(before.model)
    removed = _without_missing_imports(before.model) - _without_missing_imports(after.model)
    assert not added, _difference(before.model, after.model)
    assert not removed, _difference(before.model, after.model)
    warned = {
        (focus, message)
        for r in after.model
        for _s, focus, message in r[3]
        if message.startswith(MISSING_IMPORT)
    }
    assert all(focus != "<https://w3id.org/hisqu/dmw/terms>" for focus, _ in warned), sorted(warned)
    assert len(warned) == RG_MISSING_IMPORTS, sorted(warned)


def _without_corpus(rg: Path) -> None:
    """RG's seed without its corpus: its processes, data model and history."""
    manifest = json.loads((rg / "seed.json").read_text(encoding="utf-8"))
    for key in ("corpus_source", "document_records"):
        manifest.pop(key, None)
    (rg / "seed.json").write_bytes(readable_json_bytes(manifest))


def _without_missing_imports(results: frozenset[Finding]) -> frozenset[Finding]:
    """The results with QP-13's findings left out, and its shapes graph's status with them."""
    return frozenset(
        (section, title, "" if missing else status, kept)
        for section, title, status, findings in results
        for kept in (tuple(f for f in findings if not f[2].startswith(MISSING_IMPORT)),)
        for missing in (kept != findings,)
    )


def _shipped_before(standing: Standing) -> str:
    assert isinstance(standing.pins, dict)
    (version,) = standing.pins.values()
    return str(version)


def _project_named(client: httpx2.Client, headers: dict[str, str], name: str) -> str:
    listed = client.get("/api/projects", headers=headers)
    assert listed.status_code == 200, listed.text
    (project,) = [str(p["id"]) for p in listed.json() if p["name"] == name]
    return project


def _pin_moved(
    client: httpx2.Client,
    headers: dict[str, str],
    project: str,
    pins: dict[str, str],
    name: str,
    *,
    caplog: pytest.LogCaptureFixture,
) -> bool | None:
    """True once the project pins `pins`; fails fast when the library owner's log records a
    refusal or error for `project`, instead of waiting out the timeout."""
    if _pins(client, headers, project, BINDINGS[name]) == pins:
        return True
    for record in list(caplog.records):
        if record.name != _LIBRARY_LOGGER:
            continue
        message = record.getMessage()
        if record.levelno >= logging.ERROR:
            pytest.fail(
                f"The DMW library background task failed while moving {name}'s pin: {message}"
            )
        fields: object = getattr(record, "dmw_fields", None)
        if not isinstance(fields, dict) or fields.get("project") != project:
            continue
        if message == _PIN_UPDATED and fields.get("update") in {"applied", "current"}:
            actual = _pins(client, headers, project, BINDINGS[name])
            if actual == pins:
                return True
            pytest.fail(
                f"{name}'s pin log recorded {fields}, but its bindings hold {actual} "
                f"instead of {pins}."
            )
        if message in {_PIN_UPDATED, _PIN_NOT_KEPT}:
            offers = _open_offers(client, headers, project)
            pytest.fail(
                f"The installation did not move {name}'s pin: {message} ({fields}); "
                f"open offers: {offers}"
            )
    return None


def _standing(client: httpx2.Client, headers: dict[str, str], project: str, name: str) -> Standing:
    checks = client.get(f"/api/projects/{project}/content/ontology/checks", headers=headers)
    assert checks.status_code == 200, checks.text
    terms = client.get(f"/api/projects/{project}/content/ontology/terms", headers=headers)
    assert terms.status_code == 200, terms.text
    body = checks.json()
    listed = terms.json()
    return Standing(
        pins=_pins(client, headers, project, BINDINGS[name]),
        model=_results("model", body["results"]),
        process=_results("process", body["process"]["results"]),
        terms=len(listed["terms"]) if isinstance(listed, dict) else 0,
    )


def _results(section: str, results: list[JsonValue]) -> frozenset[Finding]:
    found: set[Finding] = set()
    for result in results:
        assert isinstance(result, dict)
        findings = result.get("findings")
        found.add(
            (
                section,
                str(result.get("title") or result.get("kind")),
                str(result.get("status")),
                tuple(
                    sorted(
                        (str(f["severity"]), str(f.get("focus") or ""), str(f["message"]))
                        for f in (findings if isinstance(findings, list) else [])
                        if isinstance(f, dict)
                    )
                ),
            )
        )
    return frozenset(found)


def _failing(results: frozenset[Finding]) -> frozenset[Finding]:
    return frozenset(r for r in results if r[2] in OPEN_CHECK_STATUSES)


def _difference(before: frozenset[Finding], after: frozenset[Finding]) -> str:
    return f"only before: {sorted(before - after)}\nonly after: {sorted(after - before)}"
