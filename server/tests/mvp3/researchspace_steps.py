"""Steps 7 to 12 of the round trip: ResearchSpace, signed in through DMW (docs/mvp3/
build-plan.md, The round-trip test). Fictional data on the stack `just rs-up` started.

Step 9 is a real save: the historian's ResearchSpace session (DMW → Hydra → ResearchSpace)
posts what a generated form posts, through rs-gateway, which asks ResearchSpace who the
session is and sends the capture to DMW (CP-1). The retry check sends one capture twice
to DMW's capture route with the gateway's token, as the gateway does when an answer is lost:
the gateway mints the capture ID, so a browser cannot repeat it.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final
from urllib.parse import quote
from uuid import uuid4

from dmw.api.companion_proposals import CompanionProposals
from dmw.data import AdmissionState
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf import Literal, Quad
from dmw.kernel.rdf_vocabularies import RDFS
from tests.api.companion_live import ISSUER, RESEARCHSPACE_ORIGIN, Browser, researchspace_query
from tests.fictional_ontologies import FICTIONAL_NAMESPACE
from tests.mvp3.content_steps import accept_result, publish_version
from tests.mvp3.researchspace_stack import (
    APP_ID,
    correction_settings,
    delete_graph,
    generate_for_release,
    graph_triples,
    historian_browser,
    replace_value,
    save_form,
    service_token,
    store_update,
)
from tests.mvp3.upstream import extraction_path, read_result
from tests.support import at, each, waiting_request

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.data import Admission
    from tests.mvp3.live_stack import RoundTrip

EX: Final = FICTIONAL_NAMESPACE
NAME: Final = f"{EX}name"
GRANTED_ON: Final = f"{EX}grantedOn"
XSD_DATE: Final = "http://www.w3.org/2001/XMLSchema#date"
CORRECTED_DATE: Final = "1431-03-08"
HAS_PART: Final = "http://purl.org/dc/terms/hasPart"


@dataclass
class ResearchSpaceRun:
    """What steps 7 to 12 learn and check later."""

    browser: Browser = field(default_factory=Browser)
    subject: str = ""
    correction: Admission | None = None
    retried: Admission | None = None


def _configure_corrections(state: RoundTrip) -> None:
    """Point the companion app at the seeded "Correct knowledge data" version, which exists
    only after seeding (as `CaptureWorld.configure` does)."""
    resources = state.resources
    proposals = CompanionProposals(
        accounts=resources.accounts,
        content=resources.content,
        knowledge=resources.knowledge,
        threads=resources.threads,
        apps=(correction_settings(state),),
        now=lambda: datetime.now(UTC),
    )
    state.replace_resources(replace(resources, companion_proposals=proposals))


def _wait_for_text(state: RoundTrip, browser: Browser, sparql: str, expected: str) -> int:
    rows = state.wait_until(
        lambda: researchspace_query(browser, sparql),
        lambda found: any(row["s"]["value"] == expected for row in found),
        f"ResearchSpace to find {expected}",
        timeout=120,
    )
    return len(rows)


def step_7_researchspace(state: RoundTrip, run: ResearchSpaceRun) -> None:
    """Class and individual pages answer with label and DMW IRI; keyword search finds the
    individual. Read as the historian, through rs-gateway."""
    installed = generate_for_release(state, 2, label_predicate=NAME)
    assert installed > 0
    run.browser, run.subject = historian_browser()
    person = state.results["b_revision"].entity_iris["ortwin"]
    for iri in (f"{EX}Person", person):
        status, _, page = run.browser.get(
            f"{RESEARCHSPACE_ORIGIN}/rest/template/html?iri={quote(iri, safe='')}"
        )
        assert status == 200, (status, page[:300])
        assert iri in page.decode()
        assert "Open in DMW" in page.decode()
    # ResearchSpace's label service knows the model's rdfs:label at once.
    status, _, body = run.browser.post(
        f"{RESEARCHSPACE_ORIGIN}/rest/data/rdf/utils/getLabelsForRdfValue"
        "?repository=default&preferredLanguage=en",
        compact_json_text([f"{EX}Person"]).encode(),
        "application/json",
        {"Accept": "application/json"},
    )
    assert status == 200, (status, body[:300])
    assert "Person" in body.decode(), body[:300]
    # An individual's page asks for its label along the generated label paths. The label
    # service reads `preferredLabels` from ui.prop at start only (finding in As built M3-9).
    labels = researchspace_query(
        run.browser, f"SELECT ?label WHERE {{ <{person}> <{RDFS['label'].value}>|<{NAME}> ?label }}"
    )
    assert [row["label"]["value"] for row in labels] == ["Ortwin Fabelmann"], labels
    rows = _wait_for_text(
        state,
        run.browser,
        f"SELECT DISTINCT ?s WHERE {{ ?s <{NAME}> ?label . ?text "
        '<http://qlever.cs.uni-freiburg.de/builtin-functions/contains-word> "fabelmann*" ; '
        "<http://qlever.cs.uni-freiburg.de/builtin-functions/contains-entity> ?label . }",
        person,
    )
    print(f"step 7: {installed} configuration graphs, keyword rows {rows}")  # noqa: T201


def _result_output(state: RoundTrip, key: str) -> tuple[str, int, dict[str, JsonValue]]:
    """The result's Thread, the entry to fork at, and its recorded instance data as the
    answer the correction step takes."""
    facts = at(state.get(extraction_path(key)), "facts")
    assert isinstance(facts, dict)
    generation = facts["generation"]
    assert isinstance(generation, dict)
    fork_at = (
        generation["result_entry"] if generation["kind"] == "agent_turn" else facts["output_entry"]
    )
    instance_data = facts["instance_data"]
    assert isinstance(instance_data, dict)
    output: dict[str, JsonValue] = {
        "output_kind": "instance_data",
        "document": facts["document"],
        "model": instance_data["model"],
        "statements": instance_data["statements"],
    }
    return str(facts["thread_id"]), int(str(fork_at)), output


def step_8_correct_in_dmw(state: RoundTrip, run: ResearchSpaceRun) -> None:
    """The historian corrects a name through "Correct knowledge data" on DMW's own surface;
    one revision by the historian; version 3; version 2 unchanged."""
    del run  # every ResearchSpace step takes the run; this one leaves it as it is
    _configure_corrections(state)
    base = state.results["c"]
    thread, fork_at, output = _result_output(state, base.key)
    historian = state.historian_headers
    fork = state.post(
        f"/api/threads/{thread}/fork",
        {
            "at_entry": fork_at,
            "title": "Correct knowledge data",
            "workflow": state.library_references["correct"],
            "continue_with_step": "correct",
            "client_request_id": "m3-9-correct-name",
        },
        status=201,
        headers=historian,
    )
    corrected_thread = str(fork["thread_id"])
    if waiting_request(fork) is None:
        state.post(
            f"/api/threads/{corrected_thread}/turns",
            {"kind": "step", "step_key": "correct", "client_request_id": "m3-9-correct-step"},
            status=201,
            headers=historian,
        )
    waiting = _ok_get(state, f"/api/threads/{corrected_thread}", historian)
    statements = output["statements"]
    assert isinstance(statements, list)
    changed = 0
    for statement in statements:
        assert isinstance(statement, dict)
        triples = statement["triples"]
        assert isinstance(triples, list)
        for index, triple in enumerate(triples):
            if f"<{NAME}>" in str(triple):
                triples[index] = str(triple).replace('"Imma Erfunden"', '"Imma von Erfunden"')
                changed += 1
    assert changed == 1, output
    answer = state.post(
        f"/api/threads/{corrected_thread}/human-inputs",
        {
            "answers_entry": waiting_request(waiting),
            "result": output,
            "comment": "The register gives the abbess's family name with 'von'.",
            "client_request_id": "m3-9-correct-answer",
        },
        status=201,
        headers=historian,
    )
    key = f"{corrected_thread}#{answer['number']}"
    corrected = state.get(extraction_path(key))
    assert at(corrected, "state") == "proposed"
    assert at(corrected, "facts", "generation", "kind") == "human_review"
    assert at(corrected, "facts", "generation", "reviewer") == state.historian_id
    revision = read_result(state, key)
    assert revision.entity_iris == base.entity_iris, "Q-118 (b): the lineage keeps its IRIs"
    accept_result(state, revision)
    state.results["c_corrected"] = revision
    publish_version(state, 3, [state.results[k] for k in ("b_revision", "c_corrected", "a_prime")])
    _assert_unchanged(state, 2)


def _ok_get(state: RoundTrip, path: str, headers: dict[str, str]) -> dict[str, JsonValue]:
    response = state.client.get(path, headers=headers)
    assert response.status_code == 200, response.text
    body: dict[str, JsonValue] = response.json()
    return body


def _assert_unchanged(state: RoundTrip, number: int) -> None:
    package = state.client.get(
        f"/api/datasets/{state.dataset_id}/versions/{number}/package", headers=state.curator_headers
    )
    assert package.status_code == 200, package.text
    assert package.content == state.releases[number].package, f"version {number} changed"


def _lineage_admissions(state: RoundTrip, result_key: str) -> tuple[Admission, ...]:
    """The companion proposals on the lineage of `result_key`. No public read lists them
    (gap recorded in As built M3-9), so this reads module D's records."""
    facts = at(state.get(extraction_path(result_key)), "facts")
    assert isinstance(facts, dict)
    instance_data = facts["instance_data"]
    assert isinstance(instance_data, dict)
    project = ProjectId.parse(str(facts["project_id"]))
    root = str(instance_data["entity_root"] or str(facts["source"]))
    records = state.resources.knowledge.connected_apps._records  # noqa: SLF001
    return state.run_on_server(lambda: records.of_lineage(APP_ID, project, root))


def _date_triple(state: RoundTrip) -> tuple[str, str]:
    """The petition of entry 1's re-run and its published date, as an N-Triples term."""
    petition = state.results["a_prime"].entity_iris["petition1"]
    body = state.get(extraction_path(state.results["a_prime"].key))
    (triple,) = (
        str(triple)
        for statement in each(body, "instance_statements")
        for triple in each(statement, "triples")
        if f"<{petition}> <{GRANTED_ON}> " in str(triple)
    )
    return petition, triple.split(f"<{GRANTED_ON}> ", 1)[1].removesuffix(" .").strip()


def step_9_save_in_researchspace(state: RoundTrip, run: ResearchSpaceRun) -> None:
    """A real save in ResearchSpace as the historian: one durable proposal naming account,
    base publication, old/new quads and evidence; a retry adds nothing; republishing keeps
    the pending record; drift still blocks a push."""
    generate_for_release(state, 3, label_predicate=NAME)
    marker = state.releases[3].iri
    petition, old = _date_triple(state)
    status, answer = save_form(
        run.browser,
        marker,
        replace_value(marker, petition, GRANTED_ON, old, f'"{CORRECTED_DATE}"^^<{XSD_DATE}>'),
    )
    assert status == 200, (status, answer)
    assert answer["route"] == "instance_correction", answer
    assert answer["delivered"] is True, answer
    (admission,) = (
        a
        for a in _lineage_admissions(state, state.results["a_prime"].key)
        if a.proposal.proposal_id == answer["proposal_id"]
    )
    proposal = admission.proposal
    assert proposal.human_binding.user_id == state.historian_id
    assert proposal.human_binding.subject == run.subject
    assert proposal.publication_version == 3
    assert proposal.form.marker_graph == marker
    assert [_lexical(q) for q in proposal.deletions] == [old.split('"')[1]]
    assert [_lexical(q) for q in proposal.additions] == [CORRECTED_DATE]
    assert proposal.evidence, "the corrected statement keeps its evidence"
    assert admission.state is AdmissionState.DELIVERED
    assert admission.answer_ref is not None
    run.correction = admission
    _retry_adds_nothing(state, run, marker)
    # Republication keeps the pending record (CP-6): the envelope lives in D's records.
    exported = state.post(
        f"/api/datasets/{state.dataset_id}/versions/3/exports",
        {"target_id": "researchspace-qlever"},
        status=201,
        headers=state.curator_headers,
    )
    assert exported["state"] == "succeeded", exported
    (kept,) = (
        a
        for a in _lineage_admissions(state, state.results["a_prime"].key)
        if a.proposal.proposal_id == proposal.proposal_id
    )
    assert kept == admission
    assert at(state.get(extraction_path(str(admission.answer_ref))), "state") == "proposed"
    _drift_blocks_a_push(state, marker)


def _lexical(quad: Quad) -> str:
    value = quad.object
    return value.lexical if isinstance(value, Literal) else value.value


def _retry_adds_nothing(state: RoundTrip, run: ResearchSpaceRun, marker: str) -> None:
    """The gateway's retry: the same capture twice gives one admission and one answer."""
    person = state.results["c_corrected"].entity_iris
    (iri,) = (value for name, value in person.items() if name != "petition1")
    capture: dict[str, JsonValue] = {
        "schema": "dmw-companion-capture/1",
        "capture_id": str(uuid4()),
        "actor": {"issuer": ISSUER, "subject": run.subject},
        "captured_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "marker_graph": marker,
        "repository": "default",
        "updates": [
            *replace_value(
                marker, iri, NAME, '"Imma von Erfunden"', '"Imma von Erfunden zu Anderswo"'
            )
        ],
        "software": "dmw-rs-gateway/1",
        "page": None,
    }
    answers = [
        state.post(
            f"/api/companion-apps/{APP_ID}/captures",
            capture,
            status=202,
            headers={"Authorization": f"Bearer {service_token()}"},
        )
        for _ in range(2)
    ]
    assert answers[0] == answers[1], answers
    lineage = _lineage_admissions(state, state.results["c"].key)
    retried = [a for a in lineage if a.proposal.delegation_ref == capture["capture_id"]]
    assert len(retried) == 1, lineage
    run.retried = retried[0]


def _drift_blocks_a_push(state: RoundTrip, marker: str) -> None:
    """A write into a published graph from outside DMW blocks the next export."""
    graph = next(
        line.rsplit(" ", 2)[1].strip("<>")
        for line in state.releases[3].package.decode().splitlines()
        if "/extractions/" in line
    )
    drift = f'<urn:fictional:drift> <{RDFS["label"].value}> "drift"'
    store_update(f"INSERT DATA {{ GRAPH <{graph}> {{ {drift} }} }}")
    refused = state.client.post(
        f"/api/datasets/{state.dataset_id}/versions/3/exports",
        json={"target_id": "researchspace-qlever"},
        headers=state.curator_headers,
    )
    body = refused.json()
    problem = body.get("problem") if refused.status_code == 201 else body
    assert isinstance(problem, dict), (refused.status_code, body)
    assert problem.get("code") == "export_target_changed", (refused.status_code, body)
    store_update(f"DELETE DATA {{ GRAPH <{graph}> {{ {drift} }} }}")
    del marker


def step_10_model_edit(state: RoundTrip, run: ResearchSpaceRun) -> None:
    """A class label edited in ResearchSpace opens a modelling Thread with the edit as
    evidence; no data result changes (M3-14, CP-12)."""
    before = state.get(f"/api/projects/{state.project_id}/knowledge-data/extractions")
    marker = state.releases[3].iri
    status, answer = save_form(
        run.browser,
        marker,
        replace_value(
            marker, f"{EX}Person", RDFS["label"].value, '"Person"@en', '"Person of record"@en'
        ),
    )
    assert status == 200, (status, answer)
    assert answer["route"] == "modelling", answer
    assert answer["state"] == "routed_to_modelling", answer
    listed = state.client.get(
        f"/api/projects/{state.project_id}/content/change-sets?state=open",
        headers=state.curator_headers,
    )
    assert listed.status_code == 200, listed.text
    (change,) = (item for item in listed.json() if item["opened_by"] == state.historian_id)
    (origin,) = change["origin_thread_entries"]
    thread = _ok_get(state, f"/api/threads/{origin.split('#')[0]}", state.historian_headers)
    assert thread["title"], thread
    after = state.get(f"/api/projects/{state.project_id}/knowledge-data/extractions")
    assert after == before, "a model edit changes no data result"


def step_11_curator_accepts(state: RoundTrip, run: ResearchSpaceRun) -> None:
    """The curator accepts the ResearchSpace correction; version 4; ResearchSpace shows the
    corrected value; a new read finds no drift; versions 1 to 3 byte-identical."""
    assert run.correction is not None
    assert run.correction.answer_ref is not None
    corrected = read_result(state, str(run.correction.answer_ref))
    accept_result(state, corrected)
    state.results["a_corrected"] = corrected
    publish_version(
        state, 4, [state.results[k] for k in ("b_revision", "c_corrected", "a_corrected")]
    )
    petition = corrected.entity_iris["petition1"]
    release = state.releases[4].iri
    # What version 4 publishes: the graphs its release graph lists (K-5, dcterms:hasPart).
    current = researchspace_query(
        run.browser,
        f"SELECT ?d WHERE {{ GRAPH <{release}> {{ ?release <{HAS_PART}> ?g }} "
        f"GRAPH ?g {{ <{petition}> <{GRANTED_ON}> ?d }} }}",
    )
    assert [row["d"]["value"] for row in current] == [CORRECTED_DATE], current
    # QLever's default graph is the union of every version ever exported (RS-2, K-7 never
    # removes a graph), so an unfiltered read also sees the superseded revision's value.
    union = researchspace_query(
        run.browser, f"SELECT ?d WHERE {{ <{petition}> <{GRANTED_ON}> ?d }}"
    )
    print(f"step 11: union read of the date: {sorted(r['d']['value'] for r in union)}")  # noqa: T201
    again = state.post(
        f"/api/datasets/{state.dataset_id}/versions/4/exports",
        {"target_id": "researchspace-qlever"},
        status=201,
        headers=state.curator_headers,
    )
    assert again["state"] == "succeeded", again
    for number in (1, 2, 3):
        _assert_unchanged(state, number)


def step_12_clean_up(state: RoundTrip, run: ResearchSpaceRun) -> None:
    """The test's graphs and repositories go; `just rs-down` stops the containers."""
    del run  # every ResearchSpace step takes the run; this one leaves it as it is
    graphs = {
        line.rsplit(" ", 2)[1].strip("<>")
        for release in state.releases.values()
        for line in release.package.decode().splitlines()
        if line.strip()
    }
    for graph in sorted(graphs):
        delete_graph(graph)
        assert graph_triples(graph) == 0, graph
    for folder in ("repositories", "upstream", "pc1", "pc2"):
        shutil.rmtree(state.directory / folder, ignore_errors=True)
    print("step 12: graphs removed; stop the stack with `just rs-down`")  # noqa: T201
