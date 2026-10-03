"""Exact offline publication candidate and released-check fixture."""

from __future__ import annotations

import json
from dataclasses import asdict, replace

from datamodel_workflow.datamodel.snapshots.models import SnapshotManifest, git_blob_sha
from datamodel_workflow.datamodel.publish.core import PublicationCandidate, identity
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import (
    CompetencyQuestion,
    ContentInput,
    ExpectedAnswer,
    RdfInput,
    ValidationInput,
    ValidationPolicy,
)


def real_release_bundle() -> tuple[PublicationCandidate, ValidationInput]:
    ex = "https://example.test/"
    own_base = (
        f"@prefix ex: <{ex}> . @prefix owl: <http://www.w3.org/2002/07/owl#> . "
        "ex:Person a owl:Class ."
    ).encode()
    own_final = (
        own_base
        + b'\n<https://example.test/Person> <http://www.w3.org/2000/01/rdf-schema#label> "Person" .'
    )
    imported = b"<https://other.test/Term> a <http://www.w3.org/2002/07/owl#Class> ."
    shapes = (
        f"@prefix ex: <{ex}> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
        "ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ."
    ).encode()
    import_shapes = b"<https://other.test/S> a <http://www.w3.org/ns/shacl#NodeShape> ."
    cq = CompetencyQuestion(
        "known",
        "Is there a person?",
        "human",
        "review:1",
        "own",
        "document",
        f"ASK {{ ?s a <{ex}Person> }}",
        expected=ExpectedAnswer("review:1", ask=True),
        source_commit_sha="a" * 40,
        reviewed_revision="review:1",
    )
    new_cq = CompetencyQuestion(
        "new",
        "Is a person present?",
        "thread:1",
        "draft:1",
        "own",
        "document",
        f"ASK {{ ?s a <{ex}Person> }}",
        expected=ExpectedAnswer("review:2", ask=True),
        reviewed_revision="review:2",
    )

    def catalogue(module: str, entries: list[CompetencyQuestion]) -> bytes:
        return json.dumps(
            {
                "schema_version": 1,
                "module_id": module,
                "cqs": [asdict(item) for item in entries],
            }
        ).encode()

    own_cqs, import_cqs = catalogue("own", [cq]), catalogue("import", [])
    base_files = {
        "own.ttl": own_base,
        "import.ttl": imported,
        "own-shapes.ttl": shapes,
        "import-shapes.ttl": import_shapes,
        "own-cqs.json": own_cqs,
        "import-cqs.json": import_cqs,
    }
    files = {
        **base_files,
        "own.ttl": own_final,
        "own-cqs.json": catalogue("own", [cq, new_cq]),
    }

    def pinned(path: str) -> dict[str, str]:
        content = base_files[path]
        return {
            "repository": "HisQu/test",
            "commit_sha": "a" * 40,
            "path": path,
            "sha256": digest(content),
            "blob_sha": git_blob_sha(content),
        }

    manifest = SnapshotManifest.model_validate_json(
        json.dumps(
            {
                "root_module_ids": ["own", "import"],
                "import_edges": [],
                "modules": [
                    {
                        "module_id": module,
                        "ontology_iri": f"{ex}{module}",
                        "declaration_present": True,
                        "tbox": pinned(tbox),
                        "artifacts": [
                            {"role": "shapes", "source": pinned(shape)},
                            {"role": "cqs", "source": pinned(cqs)},
                        ],
                    }
                    for module, tbox, shape, cqs in (
                        ("own", "own.ttl", "own-shapes.ttl", "own-cqs.json"),
                        (
                            "import",
                            "import.ttl",
                            "import-shapes.ttl",
                            "import-cqs.json",
                        ),
                    )
                ],
            }
        )
    )

    def rdf(path: str) -> RdfInput:
        return RdfInput(path, files[path], digest(files[path]))

    catalogues = {
        module: ContentInput(path, files[path], digest(files[path]))
        for module, path in (("own", "own-cqs.json"), ("import", "import-cqs.json"))
    }
    input_hashes = {path: digest(content) for path, content in files.items()}
    validation = ValidationInput(
        closure_sha256=manifest.closure_sha256,
        modules=(rdf("own.ttl"), rdf("import.ttl")),
        abox=RdfInput(
            "abox.ttl",
            f"<{ex}alice> a <{ex}Person> .".encode(),
            digest(f"<{ex}alice> a <{ex}Person> .".encode()),
        ),
        shapes=RdfInput(
            "@publication/combined_shapes.ttl",
            shapes + b"\n" + import_shapes,
            digest(shapes + b"\n" + import_shapes),
        ),
        cqs=(cq, new_cq),
        policy=ValidationPolicy(require_reviewed=True, require_shapes=True),
        owned_terms=(ex + "Person",),
        manifest_json=manifest.model_dump_json().encode(),
        shapes_origin="human",
        shapes_review_revision="review:1",
        cq_catalogues=catalogues,
        candidate_source_hashes=input_hashes,
        candidate_tree_sha256=identity(input_hashes),
        candidate_owned_paths=("own.ttl", "own-shapes.ttl", "own-cqs.json"),
        candidate_shape_modules=(rdf("own-shapes.ttl"), rdf("import-shapes.ttl")),
    )
    proposed = PublicationCandidate(
        "HisQu/test",
        "main",
        "a" * 40,
        "thread",
        "draft",
        1,
        "owner",
        "project",
        files,
        {
            path: digest(files[path])
            for path in ("import.ttl", "import-shapes.ttl", "import-cqs.json")
        },
        {"generated/combined.nt": own_final},
        validation,
        "review:1",
    )
    released_manifest = manifest.model_dump(mode="json")
    own_release = released_manifest["modules"][0]
    for source in (
        own_release["tbox"],
        *(artifact["source"] for artifact in own_release["artifacts"]),
    ):
        source["commit_sha"] = "c" * 40
        source["sha256"] = digest(files[source["path"]])
        source["blob_sha"] = git_blob_sha(files[source["path"]])
    final_manifest = SnapshotManifest.model_validate_json(json.dumps(released_manifest))
    final_check = replace(
        validation,
        closure_sha256=final_manifest.closure_sha256,
        manifest_json=final_manifest.model_dump_json().encode(),
        candidate_tree_sha256=None,
        candidate_source_hashes={},
        candidate_owned_paths=(),
    )
    return proposed, final_check


class FakeGit:
    def __init__(self) -> None:
        self.current = "a" * 40
        self.tags: dict[str, str] = {}
        self.commits = 0
        self.advances = 0
        self.last_files: dict[str, bytes] = {}
        self.fail_at: str | None = None

    def head(self, repository: str, branch: str) -> str:
        return self.current

    def commit(
        self, value: PublicationCandidate, files: dict[str, bytes], commit_time: str
    ) -> str:
        self.commits += 1
        self.last_files = dict(files)
        owned = "module.ttl" if "module.ttl" in files else "own.ttl"
        assert files[owned] == value.source_files[owned]
        assert files["publication/receipt.json"]
        if self.fail_at == "commit_response":
            self.fail_at = None
            raise RuntimeError("lost acknowledgement after Git commit creation")
        return "c" * 40

    def advance(self, repository: str, branch: str, commit: str) -> None:
        self.current = commit
        self.advances += 1
        if self.fail_at == "advance":
            self.fail_at = None
            raise RuntimeError("lost acknowledgement after ref update")

    def tag(self, repository: str, tag: str) -> str | None:
        return self.tags.get(tag)

    def create_tag(self, repository: str, tag: str, commit: str) -> None:
        self.tags[tag] = commit
        if self.fail_at == "tag":
            self.fail_at = None
            raise RuntimeError("lost acknowledgement after tag creation")


class FakeOperations:
    def __init__(self) -> None:
        self.row: dict[str, str] | None = None
        self.latest = 0
        self.fail_at: str | None = None

    async def begin(self, operation_id: str, payload: dict[str, str]) -> dict[str, str]:
        if self.row is None:
            self.row = {**payload, "commit_time": "2026-09-24T00:00:00+00:00"}
        assert all(self.row[key] == value for key, value in payload.items())
        return self.row

    async def record_commit(self, operation_id: str, commit: str) -> None:
        assert self.row is not None
        self.row["commit"] = commit
        if self.fail_at == "commit":
            self.fail_at = None
            raise RuntimeError("lost acknowledgement after commit record")

    async def record_tag(self, operation_id: str) -> None:
        if self.fail_at == "record_tag":
            self.fail_at = None
            raise RuntimeError("Mongo tag record unavailable")

    async def record_latest(self, operation_id: str) -> None:
        self.latest += 1
        if self.fail_at == "latest":
            self.fail_at = None
            raise RuntimeError("Mongo branch registry unavailable")
