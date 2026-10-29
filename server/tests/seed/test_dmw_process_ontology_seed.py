"""DMW's own ontologies, developed and checked in DMW (J-15 a, V16, F73, D-08; built
provisionally, awaiting acceptance).

The server ships each released ontology unchanged, checked by digest. The DMW library loads
the process ontology as its core (`graph: process`) and the DMW terms beside it; the project
"DMW process ontology" loads both as its drafts (`graph: model`), with the shapes and
competency questions the 1.0.0 draft was checked by outside DMW, and DMW's own checks pass
them. The Data model page reads one closure across graphs: a project's own modules, then its
DMW basis. Fictional people only."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.graph.vocabulary import DMWP, PROCESS_NAMESPACE
from dmw.content.public.project import CheckedGraph, OntologyModuleContent
from dmw.data.module import build_check_engine
from dmw.kernel.checks import CheckRequest, InferenceMode, RdfGraphSource, ShapesCheck
from dmw.kernel.config import load_settings
from dmw.kernel.released_ontologies import released_ontologies, released_ontology
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from tests.api.test_dmw_library import _dmw_project, _installing, _log_in_headers, _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import (
    ADMINISTRATOR_EMAIL,
    PASSWORD,
    _project_with_reader,
)
from tests.seeding.in_process import TestClientTransport
from tests.support import at

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

SEEDS: Final = Path(__file__).resolve().parents[2] / "seed"
DEVELOPMENT_SEED: Final = SEEDS / "dmw-process-ontology"
WORKFLOW: Final = f"{PROCESS_NAMESPACE}Workflow"
SHAPES: Final = DEVELOPMENT_SEED / "items" / "shapes" / "ontology-development-shapes.ttl"
DEVELOPMENT_SHAPES_ID: Final = "01a18133-0fa7-74d5-8adb-331871978a07"
PROCESS_RELEASE: Final = released_ontology("dmw-process")
PROCESS_MODULE: Final = f"{PROCESS_RELEASE.name} {PROCESS_RELEASE.version}"
"""The module name the seed gives a released file (`process_seed._released_item`)."""
TERMS_RELEASE: Final = released_ontology("dmw-terms")
TERMS_MODULE: Final = f"{TERMS_RELEASE.name} {TERMS_RELEASE.version}"


def test_each_shipped_ontology_is_its_release() -> None:
    releases = {release.release: release for release in released_ontologies()}

    assert set(releases) == {"dmw-process", "dmw-terms"}
    for release in releases.values():
        assert f'owl:versionInfo "{release.version}"'.encode() in release.turtle
    assert releases["dmw-process"].version == DMWP.version


def test_the_development_project_loads_the_releases_as_its_drafts() -> None:
    seed = read_process_seed(DEVELOPMENT_SEED)
    modules = {
        item.file.content.name: item.file.content.graph
        for item in seed.items
        if isinstance(item.file.content, OntologyModuleContent)
    }

    assert modules == {
        PROCESS_MODULE: CheckedGraph.MODEL,
        TERMS_MODULE: CheckedGraph.MODEL,
    }


@pytest.mark.asyncio
async def test_the_development_shapes_find_a_missing_german_label_in_either_ontology() -> None:
    """Shapes that never fire would look like a pass (design pass X-05): each ontology loses
    one German label, and VS-01 names both terms as its focus, so the page marks them."""
    process = released_ontology("dmw-process").turtle.replace(
        b'rdfs:label "Workflow"@en , "Workflow"@de ;', b'rdfs:label "Workflow"@en ;'
    )
    terms = released_ontology("dmw-terms").turtle.replace(
        b'rdfs:label "new term"@en , "neuer Begriff"@de ;', b'rdfs:label "new term"@en ;'
    )
    assert process != released_ontology("dmw-process").turtle
    assert terms != released_ontology("dmw-terms").turtle
    engine = build_check_engine(load_settings(local_configuration_file=None).data.checks)
    engine.start()
    try:
        report = await engine.run_checks(
            CheckRequest(
                model=(
                    RdfGraphSource(name="process", turtle=process),
                    RdfGraphSource(name="terms", turtle=terms),
                ),
                data=(),
                shapes_checks=(
                    ShapesCheck(
                        check_id="shapes",
                        shapes=RdfGraphSource(name="shapes", turtle=SHAPES.read_bytes()),
                        inference=InferenceMode.OWL_2_RL,
                    ),
                ),
                competency_question_checks=(),
                run_consistency_checks=False,
            )
        )
    finally:
        await engine.stop()

    (result,) = report.results
    labels = [finding for finding in result.findings if finding.message.startswith("VS-01:")]
    assert {finding.focus for finding in labels} == {
        "<https://w3id.org/hisqu/dmw/process#Workflow>",
        "<https://w3id.org/hisqu/dmw/terms#NewTerm>",
    }


@pytest.mark.mongo_integration
@pytest.mark.library_install
def test_dmw_checks_its_own_ontologies_and_the_page_reads_one_closure(tmp_path: Path) -> None:
    settings = mongo_test_settings(tmp_path)
    try:
        with _installing(settings, tmp_path, SEEDS / "library") as client:
            fictional, _, _, reader = _project_with_reader(client)
            headers = _log_in_headers(client)
            core = str(_wait_for(lambda: _dmw_project(client, headers))["id"])
            api = DmwApiClient(TestClientTransport(client))
            user = api.log_in(ADMINISTRATOR_EMAIL, PASSWORD)
            development = seed_processes(
                api,
                read_process_seed(DEVELOPMENT_SEED),
                project_name="DMW process ontology",
                user=user,
            ).project_id

            checks = _get(client, headers, f"/api/projects/{development}/content/ontology/checks")
            failing = [result for result in _list(checks, "results") if result["status"] != "pass"]
            assert failing == []
            # The development shapes and questions ran, beside the library's model shapes.
            checked = [str(result["check_id"]) for result in _list(checks, "results")]
            assert any(check.startswith(f"{DEVELOPMENT_SHAPES_ID}@") for check in checked)
            kinds = [result["kind"] for result in _list(checks, "results")]
            assert kinds.count("competency_question") == 11

            own = _modules(client, headers, development)
            assert {
                (module["name"], module["graph"], module["library"] is None) for module in own
            } == {
                (PROCESS_MODULE, "model", True),
                (TERMS_MODULE, "model", True),
                (PROCESS_MODULE, "process", False),
                (TERMS_MODULE, "model", False),
            }
            core_modules = _modules(client, headers, core)
            assert {(module["name"], module["graph"]) for module in core_modules} == {
                (PROCESS_MODULE, "process"),
                (TERMS_MODULE, "model"),
            }
            assert all(module["library"] is None for module in core_modules)
            # Only the closure's core marks the DMW basis (Sol r1 P3).
            assert {module["name"] for module in own if module["core"]} == {PROCESS_MODULE}
            assert [module["library"] is None for module in own if module["core"]] == [False]
            terms = _get(client, headers, f"/api/projects/{core}/content/ontology/terms")
            assert WORKFLOW in {term["iri"] for term in _list(terms, "terms")}

            # The words of a version's process ontology come from its pinned core (F73).
            words = _get(client, headers, f"/api/content/process-terms?project={development}")
            assert words["core"] != _get(client, headers, "/api/content/process-terms")["core"]
            assert str(words["core"]).startswith("01a1812f-c444-7725-a8a7-438a45f48f07@")

            # The projects overview shows each project's real pin (BA11-05, H-09).
            listed = {
                project["id"]: project
                for project in client.get("/api/projects", headers=headers).json()
            }
            assert listed[core]["basis"] is None
            assert at(listed[development], "basis", "release") == PROCESS_RELEASE.version
            assert at(listed[development], "basis", "update_change_set_id") is None

            # The core is for administrators (F62, A2); its items stay readable through a
            # project that pins it.
            refused = client.get(f"/api/projects/{core}", headers=reader)
            assert refused.status_code == 403, refused.text
            refused = client.get(f"/api/projects/{core}/content/ontology/terms", headers=reader)
            assert refused.status_code == 403, refused.text
            basis = _modules(client, reader, fictional)
            assert (PROCESS_MODULE, "process") in {
                (module["name"], module["graph"]) for module in basis
            }
    finally:
        release_test_database(settings)


def _modules(
    client: TestClient, headers: dict[str, str], project: str
) -> list[dict[str, JsonValue]]:
    return _list(
        _get(client, headers, f"/api/projects/{project}/content/ontology/terms"), "modules"
    )


def _get(client: TestClient, headers: dict[str, str], path: str) -> dict[str, JsonValue]:
    response = client.get(path, headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, dict)
    return body


def _list(body: dict[str, JsonValue], key: str) -> list[dict[str, JsonValue]]:
    value = body[key]
    assert isinstance(value, list)
    return [entry for entry in value if isinstance(entry, dict)]
