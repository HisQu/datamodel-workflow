"""One seeded RG vita and its finished presentation, for the Documents proof walk.

Stage the worked example's own text and project its anchored RDF into a sandbox
accepted result. Start RG's shipped Workflow over HTTP and feed the real tool's
HTML back through a test connector. No live data or LLM is needed.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Final

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from rdflib import Graph

from dmw.accounts import ProjectRole
from dmw.api.resources import ApplicationResources
from dmw.data import CurationDecisionKind, InstanceDataFacts, RecordedEvidence, RecordedStatement
from dmw.kernel.ids import CollectionId, UserId
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import DmwApiClient, read_process_seed, seed_processes
from dmw.seeding.hosted_sources import MAIN_REFERENCE, _carried_commit
from dmw.threads.protocol.features import SERVER_FEATURES
from tests.api.connector_runs import stage_file_sets
from tests.api.library_extraction import connected_connector, upload_output
from tests.api.test_pinned_library_reads import _merged
from tests.api.test_role_item_reads import _created
from tests.api.threads_setup import ApiWorld, accept_turn, message
from tests.content.mongo_support import SETUP_TOKEN
from tests.data.knowledge.fictional_facts import agent_facts
from tests.e2e.acceptance_demo import Demo, as_object, completed, go_live, step_outputs
from tests.e2e.sandbox_seed import (
    ADA,
    KONRAD,
    Membership,
    Seed,
    approved_member,
    first_administrator,
    staged_in_process,
    text_at,
)
from tests.e2e.tool_run_world import _beating_until_answered, _receive_until
from tests.seed.rg_worked_examples import WORKED_EXAMPLES, worked_example
from tests.seed.seed_files import run_seed_tool
from tests.seeding.in_process import TestClientTransport
from tests.support import at, each
from tests.threads.services.tool_turns.test_ingestion_turns import python_runtime
from tests.threads.tool_run_support import input_value, run_finished, run_of

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from pydantic import JsonValue

    from dmw.seeding import ProcessSeed
    from tests.e2e.sandbox_seed import Account
    from tests.seed.rg_worked_examples import WorkedExample

RG: Final = Path(__file__).resolve().parents[2] / "seed/rg"
TOOL: Final = "render-regests.py"
KEYS: Final = {
    "rg-iii-01482-johannes-zadelman": "10301482",
    "rg-vi-02029-henricus-sculteti": "10602029",
}
"""Each worked example's RG key; the walk names their pages `document` and `second_document`."""


def _recorded(
    example: WorkedExample, segments: tuple[tuple[str, int], ...]
) -> tuple[RecordedStatement, ...]:
    """The example's statements as accepted, each span on its part's segment of the document."""
    statements = []
    for recorded in example.statements:
        data = Graph()
        for triple in recorded.triples:
            data.add(triple)
        statements.append(
            RecordedStatement(
                triples=tuple(sorted(data.serialize(format="nt").splitlines())),
                evidence=tuple(
                    RecordedEvidence(
                        segment=segments[part][0],
                        start=segments[part][1] + start,
                        end=segments[part][1] + end,
                        quote=example.texts[part][start:end],
                    )
                    for part, start, end in recorded.spans
                ),
                note="",
            )
        )
    return tuple(statements)


def _stage(client: TestClient) -> Seed:
    api = DmwApiClient(TestClientTransport(client))
    ada = first_administrator(api, ADA, SETUP_TOKEN)
    user = api.log_in(ada.person.email, ada.password)
    assert client.portal is not None
    resources = client.app_state["application_resources"]
    assert isinstance(resources, ApplicationResources)

    examples = {name: worked_example(name) for name in WORKED_EXAMPLES}
    shipped = read_process_seed(RG, without_saved_runs=True)
    items = tuple(
        item
        for item in shipped.items
        if item.kind.value == "ontology_module"
        or item.path.stem in {"render-regests", "render-the-regests"}
    )
    assert len([item for item in items if item.path.stem.startswith("render-")]) == 3
    assert shipped.corpus is not None
    texts = {name: "\n".join(example.texts) for name, example in examples.items()}
    records = "".join(
        compact_json_text({"key": KEYS[name], "text": text, "metadata": {}}) + "\n"
        for name, text in texts.items()
    )
    corpus = replace(shipped.corpus, source=None, documents_json_lines=records.encode())
    subset = replace(
        shipped,
        corpus=corpus,
        layers=(replace(shipped.layers[0], items=items),),
        curated_kinds=frozenset(item.kind for item in items),
        history=(),
        libraries=(),
        retired=(),
        retired_runs=(),
        hosted_sources=(),
        recorded_documents=(),
    )
    report = seed_processes(api, subset, project_name="RG", user=user)
    assert report.corpus is not None
    version = report.corpus.corpus_version
    corpus_path = f"/corpora/{report.corpus.corpus_id}/versions/{version.split('@')[1]}"
    _host_viewer(api, resources, report.project_id, shipped)
    world = _pair(client, api, report.project_id, ada)
    _bind_view(world, ada)
    documents = {}
    for entry in each(api.json("GET", f"{corpus_path}/documents"), "documents"):
        document = text_at(entry, "reference")
        segments = tuple(
            each(api.json("GET", f"/content/documents/{document}"), "segments", "children")
        )
        bounds = [(int(str(at(s, "start"))), int(str(at(s, "end")))) for s in segments]
        (name,) = (
            name
            for name, example in examples.items()
            if [texts[name][start:end] for start, end in bounds] == list(example.texts)
        )
        on = tuple(
            (f"{document}#{text_at(segment, 'path')}", start)
            for segment, (start, _) in zip(segments, bounds, strict=True)
        )
        statements = _recorded(examples[name], on)
        _accept(
            client,
            resources,
            api,
            project=report.project_id,
            version=version,
            document=document,
            ada=ada,
            statements=statements,
            entry=7 + WORKED_EXAMPLES.index(name),
        )
        # The second is left without a page: opening it renders one by itself (IM-DOCUMENTS).
        if name == WORKED_EXAMPLES[0]:
            _present(
                Demo(world, api, report.project_id, version, document),
                len(statements),
                KEYS[name],
            )
        documents[name] = document
    reader = approved_member(api, KONRAD, Membership(report.project_id, ProjectRole.CONTRIBUTOR))
    first, second = (f"/documents/{documents[name]}" for name in WORKED_EXAMPLES)
    return Seed({"historian": reader}, {"document": first, "second_document": second})


def _host_viewer(
    api: DmwApiClient, resources: ApplicationResources, project: str, shipped: ProcessSeed
) -> None:
    (source,) = shipped.hosted_sources
    hosted = api.json("POST", f"/projects/{project}/sources", json_body={"name": source.name})
    repository = CollectionId.parse(text_at(hosted, "repository_id"))
    location = resources.content.hosting.directory_of(repository)
    git = shutil.which("git")
    assert git is not None
    with TemporaryDirectory(prefix="rg-presentation-source-") as scratch:
        carried = Path(scratch) / "viewer"
        _carried_commit(source, RG / source.directory, carried)
        subprocess.run(  # noqa: S603 - fixed arguments and sandbox-owned repositories
            [git, "-C", str(location), "fetch", str(carried), f"{MAIN_REFERENCE}:{MAIN_REFERENCE}"],
            check=True,
            capture_output=True,
            timeout=20,
        )


def _accept(
    client: TestClient,
    resources: ApplicationResources,
    api: DmwApiClient,
    *,
    project: str,
    version: str,
    document: str,
    ada: Account,
    statements: tuple[RecordedStatement, ...],
    entry: int,
) -> None:
    model = api.project_content(project).latest_version
    sample = agent_facts(output_entry=entry)
    facts = sample.model_copy(
        update={
            "project_id": project,
            "document": document,
            "annotations": (),
            "labels": (),
            "label_list": None,
            "instance_data": InstanceDataFacts(model=model, statements=statements),
            "generation": sample.generation.model_copy(
                update={
                    "host": ada.user_id,
                    "subject": document,
                    "content_version": model,
                    "corpus_version": version,
                    "references_read": (document,),
                }
            ),
        }
    )
    extractions = resources.knowledge.extractions
    assert client.portal is not None
    client.portal.call(extractions.record, facts)
    client.portal.call(
        partial(
            extractions.decide,
            facts.source,
            kind=CurationDecisionKind.ACCEPT,
            comment="Seeded RG worked example",
            curator=UserId.parse(ada.user_id),
        )
    )


def _bind_view(world: ApiWorld, ada: Account) -> None:
    """RG's own document view, bound as the RG project binds it, so its results read as RG's
    do. The rest of RG's bindings name items this world leaves out."""
    view = json.loads((RG / "items/artifacts/abox-view.json").read_bytes())
    shown = {"name": view["name"], "schema": view["schema"], "content": view["content"]}
    merged = _merged(world.client, world.headers, world.project_id, ada.user_id, [_created(shown)])
    reference = text_at(each(merged, "items")[0], "new")
    roles: JsonValue = {"abox_view": reference.split("@")[0]}
    bindings: dict[str, JsonValue] = {
        "name": "RG bindings",
        "schema": "dmw-bindings/1",
        "content": {"module": "project", "libraries": {}, "roles": roles},
    }
    _merged(world.client, world.headers, world.project_id, ada.user_id, [_created(bindings)])


def _pair(client: TestClient, api: DmwApiClient, project: str, ada: Account) -> ApiWorld:
    private = Ed25519PrivateKey.generate()
    key = base64.urlsafe_b64encode(private.public_key().public_bytes_raw()).rstrip(b"=").decode()
    request = api.json(
        "POST",
        "/connectors/device-authorizations",
        json_body={
            "public_key": key,
            "label": "Sandbox tool runner",
            "platform": {"os": "linux", "arch": "x64"},
            "connector_version": "0.0.1-fictional",
        },
    )
    code = text_at(request, "user_code")
    paired = api.json("POST", f"/connectors/device-authorizations/{code}/approve")
    session = client.post(
        "/api/accounts/sessions",
        json={
            "email": ada.person.email,
            "password": ada.password,
            "transport": "bearer",
        },
    )
    assert session.status_code == 201, session.text
    headers = {"Authorization": f"Bearer {session.json()['session_token']}"}
    return ApiWorld(client, headers, "", project, text_at(paired, "connector_id"), private, {})


def _present(demo: Demo, statement_count: int, key: str) -> None:
    """Execute the presentation's real inputs and script using the in-process connector."""
    with connected_connector(demo.world, sorted(SERVER_FEATURES)) as connector:
        started = demo.post(
            f"/projects/{demo.project_id}/document-presentations",
            {
                "subject": demo.entry,
                "client_request_id": f"rg-{key}",
            },
        )
        thread = text_at(started, "thread_id")
        go_live(demo, thread)
        start = demo.next_start(connector, thread)
        assert at(start, "step_key") == "render"
        assert at(input_value(start, "statements"), "unit_count") == statement_count
        assert run_of(start).tool.text == (RG / "items/tools" / TOOL).read_text(encoding="utf-8")
        accept_turn(connector, start)
        # The hub closes a connector silent for its heartbeat timeout: while the page is staged,
        # rendered and uploaded, the fake connector beats as a PC's does (tool_run_world).
        seen: list[str] = []
        with ThreadPoolExecutor(max_workers=1) as pool:
            call = pool.submit(_render, demo, start)
            outputs = _beating_until_answered(connector, call, [text_at(start, "turn_id")], seen)
        connector.send_text(
            message(
                "turn.finished",
                run_finished(
                    start,
                    outputs,
                    runtime=python_runtime(start),
                ),
            )
        )
        _receive_until(connector, "turn.finished.ack", seen)
        assert at(step_outputs(demo, thread, "render"), "page", "value_kind") == "html_page"
        completed(demo, thread)
    print(  # noqa: T201 - the seed log records the accepted count and completed presentation
        f"RG {key}: {statement_count} accepted statements; presentation {thread} completed."
    )


def _render(demo: Demo, start: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """RG's tool run on the turn's staged inputs, its page uploaded: the turn's `page` output."""
    with TemporaryDirectory(prefix="rg-presentation-tool-") as scratch:
        folder = Path(scratch)
        files = stage_file_sets(demo.world.client, start, folder)
        output = run_seed_tool(
            TOOL,
            {},
            folder,
            RG / "items",
            request_text=run_of(start).request.text,
            file_sets=files,
        )
        page = (folder / "out/page/regest.html").read_bytes()
        assert b'<article data-dmw-statement="' in page, "the viewer rendered statement cards"
        stored = upload_output(demo.world, start, "page", page)
    rendered = as_object(output["page"])
    rendered["page"] = stored
    return {"page": rendered}


if __name__ == "__main__":
    raise SystemExit(staged_in_process(_stage))
