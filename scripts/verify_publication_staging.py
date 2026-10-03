"""Verify the WP12 publication protocol on an explicitly named staging branch.

The six seed files come from tests/support/publication.py. This is developer
tooling, not a production publication entry point or a Core ontology fixture.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace
import json
import logging
from pathlib import Path
import re
import sys
from typing import Any

from pymongo import AsyncMongoClient

# A transitive legacy import logs MONGO_URI at INFO; never echo credentials here.
logging.getLogger("MongoDBAPI.database_connector").setLevel(logging.WARNING)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from datamodel_workflow.runtime import github as github_io  # noqa: E402
from datamodel_workflow.runtime.bounded_execution import run_bounded  # noqa: E402
from datamodel_workflow.runtime.ontology_branches import BRANCH_REGISTRY_COLLECTION  # noqa: E402
from datamodel_workflow.datamodel.snapshots.models import (  # noqa: E402
    SnapshotManifest,
    git_blob_sha,
)
from datamodel_workflow.datamodel.sources.versions import (  # noqa: E402
    build_scoped_tag_name,
    normalize_branch_slug,
)
from datamodel_workflow.datamodel.publish.core import (  # noqa: E402
    PublicationCandidate,
    check_candidate,
    publish,
)
from datamodel_workflow.runtime.github_publisher import GitHubPublisher  # noqa: E402
from datamodel_workflow.runtime.publication_operations import MongoPublicationOperations  # noqa: E402
from datamodel_workflow.datamodel.validation.identity import digest  # noqa: E402
from tests.support.publication import real_release_bundle  # noqa: E402

SHA_RE = re.compile(r"[0-9a-fA-F]{40}\Z")


def staging_candidate(
    repository: str, branch: str, expected_head: str
) -> PublicationCandidate:
    """Pin the real strict-check fixture to a staging tree containing its final source bytes."""
    fixture, _ = real_release_bundle()
    manifest_json = fixture.validation.manifest_json
    if manifest_json is None:
        raise ValueError("staging fixture has no pinned module manifest")
    manifest = SnapshotManifest.model_validate_json(manifest_json)
    payload = manifest.model_dump(mode="json")
    for module in payload["modules"]:
        for source in (
            module["tbox"],
            *(item["source"] for item in module["artifacts"]),
        ):
            content = fixture.source_files[source["path"]]
            source.update(
                repository=repository,
                commit_sha=expected_head,
                sha256=digest(content),
                blob_sha=git_blob_sha(content),
            )
    pinned = SnapshotManifest.model_validate_json(json.dumps(payload))
    validation = replace(
        fixture.validation,
        closure_sha256=pinned.closure_sha256,
        manifest_json=pinned.model_dump_json().encode(),
    )
    return replace(
        fixture,
        repository=repository,
        branch=branch,
        expected_head=expected_head,
        validation=validation,
    )


def validate_target(repository: str, branch: str, expected_head: str) -> str:
    GitHubPublisher(repository)  # Existing installation-owner policy.
    slug = normalize_branch_slug(branch)
    if slug != branch or slug in {"main", "master"}:
        raise ValueError("provide a named, nonproduction branch slug")
    if not SHA_RE.fullmatch(expected_head):
        raise ValueError("expected head must be a full 40-character Git commit SHA")
    return slug


def write_seed(directory: Path) -> list[str]:
    """Write only the synthetic input files; a human seeds a disposable Git branch."""
    fixture, _ = real_release_bundle()
    if directory.exists() and any(directory.iterdir()):
        raise ValueError("seed directory must be empty")
    directory.mkdir(parents=True, exist_ok=True)
    for path, content in fixture.source_files.items():
        target = directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return sorted(fixture.source_files)


def preflight(
    candidate: PublicationCandidate,
    tag: str,
    git: GitHubPublisher,
    recovery_commit: str | None = None,
) -> dict[str, object]:
    evidence = check_candidate(candidate, bounded_executor=run_bounded)
    head = git.head(candidate.repository, candidate.branch)
    if head not in {candidate.expected_head, recovery_commit}:
        raise ValueError(f"staging branch head changed: observed {head}")
    existing_tag = git.tag(candidate.repository, tag)
    if existing_tag is not None and existing_tag != recovery_commit:
        raise ValueError(
            f"staging tag already exists at {existing_tag}; use a fresh version"
        )
    repo_name = candidate.repository.split("/", 1)[1]
    for path, content in sorted(candidate.source_files.items()):
        remote, commit, blob = github_io.read_github_file_at_ref(
            repo_name,
            path,
            ref_type="commit",
            ref_name=candidate.expected_head,
        )
        if (
            commit != candidate.expected_head
            or remote.encode("utf-8") != content
            or blob != git_blob_sha(content)
        ):
            raise ValueError(f"staging seed mismatch at {path}")
    return {
        "repository": candidate.repository,
        "branch": candidate.branch,
        "expected_head": candidate.expected_head,
        "observed_head": head,
        "tag": tag,
        "observed_tag": existing_tag,
        "recovery_commit": recovery_commit,
        "seed_files": sorted(candidate.source_files),
        "candidate_sha256": evidence.candidate_sha256,
        "report_sha256": evidence.report.report_sha256,
        "acknowledgement_sha256": evidence.acknowledgement_sha256,
        "checks": "passed",
    }


async def execute(
    candidate: PublicationCandidate,
    *,
    tag: str,
    version: str,
    operation_id: str,
    mongo_uri: str,
    mongo_db: str,
    git: GitHubPublisher,
) -> dict[str, object]:
    if not mongo_db.startswith("dmw_publication_staging"):
        raise ValueError(
            "Mongo database must use the dmw_publication_staging namespace"
        )
    if not mongo_uri.startswith(("mongodb://localhost:", "mongodb://127.0.0.1:")):
        raise ValueError("use an explicit local staging Mongo URI")
    client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(
        mongo_uri,
        serverSelectionTimeoutMS=5000,
    )
    try:
        database = client[mongo_db]
        slug = normalize_branch_slug(candidate.branch)
        registry = database[BRANCH_REGISTRY_COLLECTION]
        operations = MongoPublicationOperations(
            database, registry_collection=BRANCH_REGISTRY_COLLECTION
        )
        prior = await operations.collection.find_one({"_id": operation_id})
        report = preflight(candidate, tag, git, prior.get("commit") if prior else None)
        current = await registry.find_one({"branch_slug": slug})
        if current is None:
            await registry.insert_one({"branch_slug": slug, "latest_version": "0.0.0"})
        first = await publish(
            candidate,
            str(report["acknowledgement_sha256"]),
            operation_id=operation_id,
            tag=tag,
            version=version,
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
        second = await publish(
            candidate,
            str(report["acknowledgement_sha256"]),
            operation_id=operation_id,
            tag=tag,
            version=version,
            git=git,
            operations=operations,
            bounded_executor=run_bounded,
        )
        row = await operations.collection.find_one({"_id": operation_id})
        latest = await registry.find_one({"branch_slug": slug})
        if (
            first != second
            or row is None
            or row.get("commit") != first
            or not row.get("latest_updated")
        ):
            raise RuntimeError(
                "publication operation did not recover to one recorded commit"
            )
        tag_commit = git.tag(candidate.repository, tag)
        branch_head = git.head(candidate.repository, candidate.branch)
        if (
            tag_commit != first
            or branch_head != first
            or not latest
            or latest.get("latest_version") != version
        ):
            raise RuntimeError(
                "staging Git ref, tag, or latest-version record differs from publication"
            )
        report["mode"] = "execute"
        report["publication"] = {
            "commit": first,
            "replay_commit": second,
            "tag_commit": tag_commit,
            "branch_head": branch_head,
            "operation_id": operation_id,
            "tag_recorded": bool(row.get("tag_created")),
            "latest_recorded": bool(row.get("latest_updated")),
            "latest_version": latest.get("latest_version") if latest else None,
            "mongo_database": mongo_db,
        }
        return report
    finally:
        await client.close()


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument(
        "--repository",
        help="Full repository name under the configured GitHub App owner",
    )
    result.add_argument("--branch", help="Dedicated nonproduction branch slug")
    result.add_argument("--expected-head", help="Full pinned staging branch commit SHA")
    result.add_argument("--version", help="Fresh semantic version for the staging tag")
    result.add_argument(
        "--operation-id", help="Stable ID reused for publication recovery"
    )
    modes = result.add_mutually_exclusive_group()
    modes.add_argument(
        "--execute", action="store_true", help="Publish and replay through GitHub/Mongo"
    )
    modes.add_argument(
        "--write-seed",
        type=Path,
        help="Write synthetic seed files locally; no Git access",
    )
    result.add_argument("--mongo-uri", help="Local staging Mongo URI (execute only)")
    result.add_argument(
        "--mongo-db", help="Isolated staging Mongo database (execute only)"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    if args.write_seed is not None:
        print(
            json.dumps(
                {
                    "synthetic_seed_directory": str(args.write_seed),
                    "files": write_seed(args.write_seed),
                },
                indent=2,
            )
        )
        return 0
    required = ("repository", "branch", "expected_head", "version", "operation_id")
    missing = [name for name in required if not getattr(args, name)]
    if missing:
        parser().error("missing required staging inputs: " + ", ".join(missing))
    if args.execute and (not args.mongo_uri or not args.mongo_db):
        parser().error("--execute requires --mongo-uri and --mongo-db")
    validate_target(args.repository, args.branch, args.expected_head)
    tag = build_scoped_tag_name(args.branch, args.version)
    candidate = staging_candidate(args.repository, args.branch, args.expected_head)
    git = GitHubPublisher(args.repository)
    if args.execute:
        report = asyncio.run(
            execute(
                candidate,
                tag=tag,
                version=args.version,
                operation_id=args.operation_id,
                mongo_uri=args.mongo_uri,
                mongo_db=args.mongo_db,
                git=git,
            )
        )
    else:
        report = preflight(candidate, tag, git)
        report["mode"] = "preflight"
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
