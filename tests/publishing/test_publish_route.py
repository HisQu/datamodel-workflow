"""HTTP publication over a real frozen modelling candidate and WP10 checker."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.datamodel_snapshots.models import (
    SnapshotManifest,
    git_blob_sha,
)
from src.datamodel_workflow.generation.modelling import prepare_modelling, run_modelling
from src.datamodel_workflow.generation.modelling_output import encode_modelling_result
from src.datamodel_workflow.generation.prompts import bundled_modelling_prompt
from src.datamodel_workflow.projects.context import DatamodelSnapshotRef
from src.datamodel_workflow.validation.identity import digest
from src.datamodel_workflow.routes.thread_publishing import create_publishing_router
from src.datamodel_workflow.threads.models import ThreadScope
from src.datamodel_workflow.validation.models import ContentInput, RdfInput
from tests.support.modelling import (
    EX,
    SOURCE,
)
from tests.support.modelling import (
    model_response as _model,
)
from tests.support.modelling import (
    modelling_base as _base,
)
from tests.support.modelling import (
    modelling_inputs as _inputs,
)
from tests.support.modelling import (
    plan_response as _plan,
)
from tests.support.publication import FakeGit, FakeOperations


def _release_inputs(*, linked: bool = False):
    base = _base()
    own_shape = f"@prefix own: <{EX}> . @prefix sh: <http://www.w3.org/ns/shacl#> . own:BaseShape a sh:NodeShape ; sh:targetClass own:Petition .".encode()
    import_shape = b"<https://external.test/Shape> a <http://www.w3.org/ns/shacl#NodeShape> ."
    shapes = (RdfInput("own-shapes.ttl", own_shape, digest(own_shape)),
              RdfInput("import-shapes.ttl", import_shape, digest(import_shape)))
    def catalogue(module: str) -> ContentInput:
        content = json.dumps({"schema_version": 1, "module_id": module,
                              "cqs": [asdict(cq) for cq in base.cqs
                                      if cq.module_id == module]}).encode()
        return ContentInput(f"{module}-cqs.json", content, digest(content))
    catalogues = {module: catalogue(module) for module in ("own", "imported")}
    source_by_path = {item.path: item for item in base.modules}
    source_by_path.update({item.path: item for item in shapes})
    source_by_path.update({item.path: item for item in catalogues.values()})
    def pin(path: str) -> dict[str, str]:
        item = source_by_path[path]
        return {"repository": "HisQu/test", "commit_sha": "a" * 40,
                "path": path, "sha256": item.sha256,
                "blob_sha": git_blob_sha(item.content)}
    manifest_payload = {
        "root_module_ids": ["own", "imported"], "import_edges": [],
        "modules": [{"module_id": module, "ontology_iri": iri,
                     "declaration_present": True, "tbox": pin(tbox),
                     "artifacts": [{"role": "shapes", "source": pin(shape)},
                                   {"role": "cqs", "source": pin(cqs)}]}
                    for module, iri, tbox, shape, cqs in (
                        ("own", EX + "ontology", "own.ttl", "own-shapes.ttl", "own-cqs.json"),
                        ("imported", "https://external.test/ontology", "imported.ttl",
                         "import-shapes.ttl", "imported-cqs.json"))]}
    if linked:
        linked_url = "https://linked.test/ontology"
        linked_bytes = b"<https://linked.test/Term> a <http://www.w3.org/2002/07/owl#Class> .\n"
        manifest_payload.update({
            "schema_version": 2,
            "linked_data": {"policy": {}, "discovery_version": "test",
                            "canonicalizer": "test", "documents": [{
                                "requested_url": linked_url, "final_url": linked_url,
                                "media_type": "text/turtle", "rdf_format": "turtle",
                                "raw_sha256": digest(linked_bytes),
                                "canonical_sha256": digest(linked_bytes),
                                "ontology_iris": []}], "resolutions": []},
        })
        base = replace(base, modules=(*base.modules,
                                      RdfInput(linked_url, linked_bytes, digest(linked_bytes))))
    manifest = SnapshotManifest.model_validate_json(json.dumps(manifest_payload))
    base = replace(base, closure_sha256=manifest.closure_sha256,
                   manifest_json=manifest.model_dump_json().encode(),
                   shapes=shapes[0], cq_catalogues=catalogues)
    return _inputs(base=base, shape_modules=shapes,
                   snapshot=DatamodelSnapshotRef(commit_sha="a" * 40,
                                                closure_sha256=base.closure_sha256))


class Collection:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    async def update_one(self, query: dict, update: dict, *, upsert: bool = False) -> None:
        if upsert and query["_id"] not in self.rows:
            self.rows[query["_id"]] = {**query, **update["$setOnInsert"]}

    async def find_one(self, query: dict) -> dict | None:
        return next((row for row in self.rows.values()
                     if all(row.get(key) == value for key, value in query.items())), None)


class Repository:
    def __init__(self, prepared: dict, output: dict) -> None:
        self.thread = {"_id": "thread", "project_id": "rg", "owner_id": "alice",
                       "task": "datamodel", "status": "accepted", "branch": "proposal",
                       "revision": 3, "current_draft": {"item_id": "draft", "revision": 1},
                       "current_attempt_id": "attempt", "work": {"prepared": prepared}}
        self.items = Collection()
        self.items.rows = {
            "draft": {"thread_id": "thread", "item_id": "draft", "type": "draft",
                      "body": {"attempt_id": "attempt", "content": output}},
            "review": {"thread_id": "thread", "type": "model_review",
                       "body.draft_item_id": "draft", "body.draft_revision": 1,
                       "body.decision": "reviewed", "body.reviewer_id": "alice",
                       "body": {"draft_item_id": "draft", "draft_revision": 1,
                                "decision": "reviewed", "reviewer_id": "alice",
                                "input_sha256": prepared["input_sha256"],
                                "prompt_sha256": prepared["prompt_sha256"]}}}
        self.threads = SimpleNamespace(database={"publication_preparations": Collection()})

    async def recover_item(self, thread_id: str, scope: ThreadScope) -> None:
        return None

    async def get(self, thread_id: str, scope: ThreadScope) -> dict:
        if thread_id != "thread" or scope.owner_id != "alice":
            raise LookupError("thread absent")
        return self.thread


@pytest.mark.asyncio
@pytest.mark.parametrize("linked", [False, True])
async def test_http_prepare_and_publish_rechecks_real_candidate(linked: bool) -> None:
    inputs = _release_inputs(linked=linked)
    prepared = prepare_modelling(inputs, prompt_yaml=bundled_modelling_prompt(), source=SOURCE)
    responses = [CompletionResponse(message=Message(role="assistant", content=value))
                 for value in (_plan(), _model())]
    async with CompletionService(MockAdapter(responses)) as completion:
        result = await run_modelling(prepared, service=completion)
    assert result.status == "proposed" and all(stage.report.valid for stage in result.stages)
    output = encode_modelling_result(prepared, result)
    repository = Repository(prepared.model_dump(mode="json"), output.model_dump(mode="json"))
    service = SimpleNamespace(repository=repository)
    git = FakeGit()
    operations = FakeOperations()

    async def factory():
        return service

    async def check_branch(branch: str) -> None:
        assert branch == "proposal"

    def scope() -> ThreadScope:
        return ThreadScope(project_id="rg", owner_id="alice")

    app = FastAPI()
    app.include_router(create_publishing_router(
        scope=scope, service_factory=factory, check_branch=check_branch,
        repository="HisQu/test", git=git, operations_factory=lambda _: operations),
        prefix="/api/threads")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        ready = await client.get("/api/threads/thread/publication/readiness")
        assert ready.status_code == 200, ready.text
        assert ready.json()["questions"][0]["query_kind"] == "ASK"
        review = {"expected_revision": 3, "draft_item_id": "draft", "draft_revision": 1,
                  "expected_head_sha": "a" * 40, "shapes_review_revision": "shape:1",
                  "reviewed_cqs": [{"question_id": "q1", "reviewed_revision": "cq:1",
                                    "ask": True}],
                  "reviewed_fixture_cqs": [{"fixture_id": "accepted-1",
                                             "question_id": "q1",
                                             "reviewed_revision": "fixture:1", "ask": True}]}
        prepared_response = await client.post("/api/threads/thread/publication/prepare", json=review)
        assert prepared_response.status_code == 200, prepared_response.text
        payload = {"expected_revision": 3, "draft_item_id": "draft", "draft_revision": 1,
                   "expected_head_sha": "a" * 40,
                   "acknowledgement_sha256": prepared_response.json()["acknowledgement_sha256"],
                   "operation_id": "release-1", "version": "1.0.0"}
        repository.thread["revision"] = 4
        stale = await client.post("/api/threads/thread/publish", json=payload)
        assert stale.status_code == 409
        repository.thread["revision"] = 3
        git.current = "d" * 40
        moved = await client.post("/api/threads/thread/publish", json=payload)
        assert moved.status_code == 422 and "branch moved" in moved.text
        git.current = "a" * 40
        released = await client.post("/api/threads/thread/publish", json=payload)
        assert released.status_code == 200, released.text
        assert released.json()["tag"] == "proposal_v1.0.0"
        assert git.commits == git.advances == 1
        assert "imported.ttl" not in git.last_files
        assert "import-shapes.ttl" not in git.last_files
        assert "imported-cqs.json" not in git.last_files
        if linked:
            linked_url = "https://linked.test/ontology"
            assert linked_url not in git.last_files
            receipt = json.loads(git.last_files["publication/receipt.json"])
            assert receipt["linked_dependency_hashes"][linked_url] == digest(
                inputs.base.modules[-1].content)
            assert linked_url not in receipt["file_hashes"]
