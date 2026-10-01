"""Copy a bounded historical corpus sample into the isolated local database.

The source is read only. Local documents are inserted or left untouched; this is
not a synchronizer and never imports accounts, jobs, sessions, or credentials.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, UTC
import hashlib
from itertools import zip_longest
import json
from pathlib import Path
import sys
from typing import Any

from bson import json_util
from dotenv import dotenv_values
from pymongo import MongoClient
from pymongo.database import Database

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.local_wp2 import LOCAL_MONGO_DB, LOCAL_MONGO_URI, ROOT, RUNTIME


TARGET_COLLECTIONS = {
    "raw": "RG_raw",
    "annotations": "annotations__main",
    "ontologies": "ontologies__main",
}
SOURCE_ALLOWED_COLLECTIONS = {
    "raw": {"RG_raw"},
    "annotations": {"annotations", "annotations__main"},
    "ontologies": {"ontologies", "ontologies__main"},
}

Document = dict[str, Any]
Bundle = dict[str, list[Document]]


@dataclass(frozen=True)
class SourceConfiguration:
    uri: str = field(repr=False)
    database: str
    raw_collection: str = "RG_raw"
    branch_registry: str = "ontology_branches"


@dataclass
class Sample:
    bundles: list[Bundle]
    collections: dict[str, str]
    skipped_invalid: int
    requested: int
    requested_related: int


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def source_configuration(checkout: Path) -> SourceConfiguration:
    """Read explicit files without changing process env or printing their values."""
    require(checkout.is_dir(), "The source checkout directory does not exist.")
    values = {}
    for name in ("env.shared", ".env"):
        path = checkout / name
        if path.is_file():
            values.update(dotenv_values(path, interpolate=False))
    uri, database = values.get("MONGO_URI"), values.get("MONGO_DB")
    if (
        not isinstance(uri, str)
        or not uri
        or not isinstance(database, str)
        or not database
    ):
        raise ValueError("Source files must define MONGO_URI and MONGO_DB.")
    require("${" not in uri, "Source MONGO_URI must be an explicit connection string.")
    require(
        values.get("RG_RAW_COLLECTION", "RG_raw") == "RG_raw"
        and values.get("ONTOLOGY_BRANCHES_COLLECTION", "ontology_branches")
        == "ontology_branches",
        "Source collection configuration is outside the supported corpus scope.",
    )
    require(
        not (uri == LOCAL_MONGO_URI and database == LOCAL_MONGO_DB),
        "The source cannot be the isolated WP2 database.",
    )
    return SourceConfiguration(uri=uri, database=database)


def validate_destination(uri: str, database: str) -> None:
    require(
        uri == "mongodb://127.0.0.1:27027" and database == "dmw_refactor_wp2",
        "Seeding is restricted to the isolated WP2 localhost database.",
    )


def source_collections(
    database: Database[Document], config: SourceConfiguration
) -> dict[str, str]:
    branch = database[config.branch_registry].find_one({"branch_slug": "main"})
    if not branch:
        raise ValueError("The source database has no main branch registry record.")
    require(branch.get("status") != "deleted", "The source main branch is deleted.")
    names = {
        "raw": config.raw_collection,
        "annotations": branch.get("annotation_collection"),
        "ontologies": branch.get("ontology_collection"),
    }
    require(
        all(name in SOURCE_ALLOWED_COLLECTIONS[kind] for kind, name in names.items()),
        "The source main branch points outside the allowed corpus collections.",
    )
    return {kind: str(name) for kind, name in names.items()}


def content_hash(document: Document) -> str:
    canonical = json_util.dumps(
        document, json_options=json_util.CANONICAL_JSON_OPTIONS, sort_keys=True
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def valid_bundle(bundle: Bundle) -> bool:
    """Reject a whole regest when a version or either direction of a link is broken."""
    if len(bundle["raw"]) != 1:
        return False
    raw = bundle["raw"][0]
    regest_id = raw.get("id")
    if not (
        "_id" in raw
        and isinstance(regest_id, str)
        and regest_id.isdigit()
        and isinstance(raw.get("header"), str)
        and bool(raw["header"].strip())
        and isinstance(raw.get("subentries"), list)
        and all(isinstance(text, str) for text in raw["subentries"])
    ):
        return False
    ids = {
        kind: {str(doc.get("_id")) for doc in bundle[kind]}
        for kind in ("annotations", "ontologies")
    }
    for kind in ("annotations", "ontologies"):
        versions = set()
        for doc in bundle[kind]:
            version = doc.get("version")
            if (
                "_id" not in doc
                or doc.get("regest_id") != regest_id
                or not isinstance(version, str)
                or not version.strip()
                or version in versions
                or (
                    doc.get("type") == "__GENERATION_PLACEHOLDER__"
                    and doc.get("value") == "pending_or_stale"
                )
            ):
                return False
            versions.add(version)
            if kind == "annotations":
                link = doc.get("ontology")
                if link is not None and (
                    not isinstance(link, dict)
                    or link.get("ontology_collection_id") not in ids["ontologies"]
                ):
                    return False
                for key in ("header_entities", "subentry_entities"):
                    entities = doc.get(key, [])
                    if not isinstance(entities, list) or any(
                        not isinstance(entity, dict)
                        or not isinstance(entity.get("type"), str)
                        or not isinstance(entity.get("value"), str)
                        for entity in entities
                    ):
                        return False
            else:
                if not all(
                    isinstance(doc.get(key), str)
                    for key in ("ontology_name", "explanation", "creator_id")
                ) or not all(
                    isinstance(doc.get(key), (str, dict)) for key in ("abox", "tbox")
                ):
                    return False
                links = doc.get("annotations") or []
                if not isinstance(links, list) or any(
                    not isinstance(link, dict)
                    or link.get("annotations_collection_id") not in ids["annotations"]
                    for link in links
                ):
                    return False
    return True


def select_sample(
    database: Database[Document], config: SourceConfiguration, limit: int, related: int
) -> Sample:
    require(1 <= limit <= 1000, "The sample size must be between 1 and 1000.")
    require(0 <= related <= limit, "Related examples must be within the sample size.")
    names = source_collections(database, config)
    annotated_ids = {
        value
        for value in database[names["annotations"]].distinct("regest_id")
        if isinstance(value, str)
    }
    ontology_ids = {
        value
        for value in database[names["ontologies"]].distinct("regest_id")
        if isinstance(value, str)
    }
    all_related = annotated_ids | ontology_ids
    # Alternate annotation-only and generated examples where both are available.
    candidates = [
        regest_id
        for pair in zip_longest(
            sorted(annotated_ids - ontology_ids), sorted(ontology_ids)
        )
        for regest_id in pair
        if isinstance(regest_id, str)
    ]
    bundles: list[Bundle] = []
    skipped = 0
    for regest_id in candidates:
        if len(bundles) >= related:
            break
        bundle: Bundle = {
            kind: list(
                database[name].find({"id" if kind == "raw" else "regest_id": regest_id})
            )
            for kind, name in names.items()
        }
        if valid_bundle(bundle):
            bundles.append(bundle)
        else:
            skipped += 1
    raw_cursor = (
        database[names["raw"]].find({"id": {"$nin": list(all_related)}}).sort("id", 1)
    )
    for raw in raw_cursor:
        if len(bundles) >= limit:
            break
        bundle = {"raw": [raw], "annotations": [], "ontologies": []}
        if valid_bundle(bundle):
            bundles.append(bundle)
        else:
            skipped += 1
    require(bool(bundles), "The source has no valid sample records.")
    return Sample(bundles, names, skipped, limit, related)


def natural_key(kind: str, document: Document) -> Document:
    if kind == "raw":
        return {"id": document["id"]}
    return {"regest_id": document["regest_id"], "version": document["version"]}


def insert_sample(database: Database[Document], sample: Sample) -> Document:
    """Insert-only, resuming partial imports without replacing local edits."""
    require(database.name == LOCAL_MONGO_DB, "Unexpected target database.")
    require(
        database.client.address == ("127.0.0.1", 27027),
        "Unexpected target MongoDB server.",
    )
    counts = {kind: {"inserted": 0, "unchanged": 0} for kind in TARGET_COLLECTIONS}
    report: Document = {
        "collections": counts,
        "imported_regest_ids": [],
        "skipped_local_conflict_ids": [],
        "content_sha256": {kind: {} for kind in TARGET_COLLECTIONS},
    }
    raw_collection = database[TARGET_COLLECTIONS["raw"]]
    if not any(
        index.get("unique") and list(index["key"]) == [("id", 1)]
        for index in raw_collection.index_information().values()
    ):
        raw_collection.create_index("id", unique=True, name="wp2_seed_unique_regest_id")
    for bundle in sample.bundles:
        require(valid_bundle(bundle), "The sample contains an invalid regest bundle.")
        pending: defaultdict[str, list[Document]] = defaultdict(list)
        unchanged: defaultdict[str, int] = defaultdict(int)
        conflict = False
        for kind, documents in bundle.items():
            for document in documents:
                matches = list(
                    database[TARGET_COLLECTIONS[kind]].find(
                        {"$or": [{"_id": document["_id"]}, natural_key(kind, document)]}
                    )
                )
                if matches:
                    if len(matches) != 1 or content_hash(matches[0]) != content_hash(
                        document
                    ):
                        conflict = True
                    else:
                        unchanged[kind] += 1
                else:
                    pending[kind].append(document)
        regest_id = bundle["raw"][0]["id"]
        if conflict:
            report["skipped_local_conflict_ids"].append(regest_id)
            continue
        # Standalone Mongo has no multi-collection transactions. Re-running this
        # command resumes an interrupted bundle using preserved document IDs.
        for kind in ("raw", "ontologies", "annotations"):
            if pending[kind]:
                database[TARGET_COLLECTIONS[kind]].insert_many(
                    pending[kind], ordered=True
                )
            counts[kind]["inserted"] += len(pending[kind])
            counts[kind]["unchanged"] += unchanged[kind]
            report["content_sha256"][kind].update(
                {str(doc["_id"]): content_hash(doc) for doc in bundle[kind]}
            )
        report["imported_regest_ids"].append(regest_id)
    return report


def seed(checkout: Path, limit: int, related: int) -> Document:
    validate_destination(LOCAL_MONGO_URI, LOCAL_MONGO_DB)
    config = source_configuration(checkout)
    source_client: MongoClient[Document] = MongoClient(
        config.uri, serverSelectionTimeoutMS=10000, appname="dmw-wp2-sample-read"
    )
    with source_client as source:
        sample = select_sample(source[config.database], config, limit, related)
    target_client: MongoClient[Document] = MongoClient(
        LOCAL_MONGO_URI, directConnection=True, serverSelectionTimeoutMS=5000
    )
    with target_client as target:
        report = insert_sample(target[LOCAL_MONGO_DB], sample)
    report.update(
        {
            "created_at": datetime.now(UTC).isoformat(),
            "source_database": config.database,
            "source_branch": "main",
            "source_collections": sample.collections,
            "target_database": LOCAL_MONGO_DB,
            "requested_regests": sample.requested,
            "requested_related_regests": sample.requested_related,
            "selected_regest_ids": [
                bundle["raw"][0]["id"] for bundle in sample.bundles
            ],
            "selected_related_regests": sum(
                bool(bundle["annotations"] or bundle["ontologies"])
                for bundle in sample.bundles
            ),
            "skipped_invalid_source_regests": sample.skipped_invalid,
            "purpose": "Historical UI test data; not a Core ontology validation baseline.",
        }
    )
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "seed-report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-checkout", type=Path, default=ROOT.parent / "datamodel-workflow"
    )
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--related", type=int, default=25)
    args = parser.parse_args()
    try:
        report = seed(args.source_checkout, args.limit, min(args.related, args.limit))
    except Exception as exc:
        # Driver exceptions can contain the connection URI. Never expose them.
        print(
            f"Seeding failed ({type(exc).__name__}). Check source checkout configuration, "
            "MongoDB connectivity, and the allowed main-branch corpus mapping. "
            "No existing local documents were overwritten; rerunning can resume a partial copy.",
            file=sys.stderr,
        )
        return 1
    print(f"Usable regests: {len(report['imported_regest_ids'])}")
    for kind, counts in report["collections"].items():
        print(f"{kind}: {counts['inserted']} inserted, {counts['unchanged']} unchanged")
    print(f"Invalid source regests skipped: {report['skipped_invalid_source_regests']}")
    print(
        f"Local edited/conflicting regests preserved: {len(report['skipped_local_conflict_ids'])}"
    )
    print(f"Manifest: {RUNTIME / 'seed-report.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
