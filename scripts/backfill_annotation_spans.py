#!/usr/bin/env python3
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import pathlib
import sys
from dataclasses import asdict, dataclass, field
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

# Direct script invocation establishes the repository import path first.
from datamodel_workflow.annotation_entities import normalize_subentry_entities  # noqa: E402
from datamodel_workflow.annotation.spans import has_valid_annotation_span  # noqa: E402

logger = logging.getLogger(__name__)
DEFAULT_DB_NAME = os.getenv("MONGO_DB", "UserData")
MAIN_BRANCH = "debug_branch_patrick"


def _entity_dict(entity: Any) -> dict[str, Any]:
    if hasattr(entity, "model_dump"):
        return dict(entity.model_dump())
    if hasattr(entity, "dict"):
        return dict(entity.dict())
    if isinstance(entity, dict):
        return dict(entity)
    return dict(getattr(entity, "__dict__", {}))


@dataclass(frozen=True)
class AnnotationSpanBackfillResult:
    entities: list[dict[str, Any]]
    omitted: list[dict[str, Any]]
    inferred_count: int
    already_valid_count: int

    @property
    def changed_count(self) -> int:
        return self.inferred_count


@dataclass(frozen=True)
class RegestAnnotationSpanBackfillResult:
    header_entities: list[dict[str, Any]]
    subentry_entities: list[dict[str, Any]]
    omitted: list[dict[str, Any]]
    inferred_count: int
    already_valid_count: int

    @property
    def changed_count(self) -> int:
        return self.inferred_count


@dataclass
class CollectionBackfillStats:
    collection: str
    scanned: int = 0
    unchanged: int = 0
    would_update: int = 0
    updated: int = 0
    missing_raw_regest: int = 0
    inferred_entities: int = 0
    already_valid_entities: int = 0
    omitted_entities: int = 0
    unresolved: list[dict[str, Any]] = field(default_factory=list)


def _build_query(args: argparse.Namespace) -> dict[str, Any]:
    query: dict[str, Any] = {}
    if args.regest_id:
        query["regest_id"] = {"$in": args.regest_id}
    if args.version:
        query["version"] = {"$in": args.version}
    return query


async def _get_annotation_collection(db_name: str, collection_name: str) -> Any:
    from MongoDBAPI.database_connector import get_collection

    return await get_collection(db_name, collection_name)


async def _get_raw_regest(regest_id: str) -> Any:
    from MongoDBAPI import RG_raw as rg_raw

    return await rg_raw.get_regest_raw_by_regest_id(regest_id)


async def _close_mongo_client() -> None:
    from MongoDBAPI.database_connector import close_mongo_client

    await close_mongo_client()


async def _resolve_branch_annotation_collection(branch: str) -> str:
    from datamodel_workflow.runtime import ontology_branches as branch_storage

    context = await branch_storage.resolve_branch_context(branch)
    return context.annotation_collection


async def _resolve_collections(args: argparse.Namespace) -> list[str]:
    collections: list[str] = []
    seen: set[str] = set()

    for collection in args.collection or []:
        if collection not in seen:
            seen.add(collection)
            collections.append(collection)

    branches = args.branch or []
    if not collections and not branches:
        branches = [MAIN_BRANCH]

    for branch in branches:
        annotation_collection = await _resolve_branch_annotation_collection(branch)
        if annotation_collection in seen:
            continue
        seen.add(annotation_collection)
        collections.append(annotation_collection)

    return collections


def _entity_report(
    *,
    document: dict[str, Any],
    entity: dict[str, Any],
    section: str,
) -> dict[str, Any]:
    report = {
        "document_id": str(document.get("_id")),
        "regest_id": document.get("regest_id"),
        "version": document.get("version"),
        "section": section,
        "type": entity.get("type"),
        "value": entity.get("value"),
    }
    if "subentry_index" in entity:
        report["subentry_index"] = entity.get("subentry_index")
    return report


def apply_annotation_spans(
    text: str,
    entities: list[Any],
) -> AnnotationSpanBackfillResult:
    spanned_entities: list[dict[str, Any]] = []
    omitted: list[dict[str, Any]] = []
    cursor = 0
    inferred_count = 0
    already_valid_count = 0

    for entity in entities:
        entity_dict = _entity_dict(entity)
        if has_valid_annotation_span(text, entity_dict):
            spanned_entities.append(entity_dict)
            cursor = max(cursor, int(entity_dict["start"]) + 1)
            already_valid_count += 1
            continue

        value = str(entity_dict.get("value") or "")
        if not value:
            spanned_entities.append(entity_dict)
            omitted.append(entity_dict)
            continue

        start = text.find(value, cursor)
        if start == -1:
            spanned_entities.append(entity_dict)
            omitted.append(entity_dict)
            continue

        end = start + len(value)
        spanned_entities.append(
            {
                **entity_dict,
                "start": start,
                "end": end,
            }
        )
        cursor = start + 1
        inferred_count += 1

    return AnnotationSpanBackfillResult(
        entities=spanned_entities,
        omitted=omitted,
        inferred_count=inferred_count,
        already_valid_count=already_valid_count,
    )


def apply_regest_annotation_spans(
    *,
    header_text: str,
    subentry_texts: list[str],
    header_entities: list[Any],
    subentry_entities: list[Any],
) -> RegestAnnotationSpanBackfillResult:
    header_result = apply_annotation_spans(header_text, header_entities)
    omitted_subentries: list[dict[str, Any]] = []
    subentry_groups: dict[int, list[dict[str, Any]]] = {}

    for entity in subentry_entities:
        entity_dict = _entity_dict(entity)
        raw_index = entity_dict.get("subentry_index")
        if isinstance(raw_index, bool) or not isinstance(raw_index, int):
            omitted_subentries.append(entity_dict)
            continue
        if raw_index < 0 or raw_index >= len(subentry_texts):
            omitted_subentries.append(entity_dict)
            continue
        subentry_groups.setdefault(raw_index, []).append(entity_dict)

    group_results: dict[int, AnnotationSpanBackfillResult] = {
        subentry_index: apply_annotation_spans(
            subentry_texts[subentry_index],
            entities,
        )
        for subentry_index, entities in subentry_groups.items()
    }
    group_entities_by_index = {
        subentry_index: iter(result.entities)
        for subentry_index, result in group_results.items()
    }

    updated_subentry_entities: list[dict[str, Any]] = []
    for entity in subentry_entities:
        entity_dict = _entity_dict(entity)
        raw_index = entity_dict.get("subentry_index")
        if (
            isinstance(raw_index, bool)
            or not isinstance(raw_index, int)
            or raw_index < 0
            or raw_index >= len(subentry_texts)
        ):
            updated_subentry_entities.append(entity_dict)
            continue
        updated_subentry_entities.append(next(group_entities_by_index[raw_index]))

    for result in group_results.values():
        omitted_subentries.extend(result.omitted)

    return RegestAnnotationSpanBackfillResult(
        header_entities=header_result.entities,
        subentry_entities=updated_subentry_entities,
        omitted=[*header_result.omitted, *omitted_subentries],
        inferred_count=header_result.inferred_count
        + sum(result.inferred_count for result in group_results.values()),
        already_valid_count=header_result.already_valid_count
        + sum(result.already_valid_count for result in group_results.values()),
    )


def _unresolved_reports(
    document: dict[str, Any],
    omitted_entities: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    for entity in omitted_entities:
        section = "subentry" if "subentry_index" in entity else "header"
        reports.append(
            _entity_report(document=document, entity=entity, section=section)
        )
    return reports


async def _backfill_collection(
    *,
    db_name: str,
    collection_name: str,
    query: dict[str, Any],
    limit: int | None,
    write: bool,
    subentry_index_base: str,
) -> CollectionBackfillStats:
    stats = CollectionBackfillStats(collection=collection_name)
    collection = await _get_annotation_collection(db_name, collection_name)
    if collection is None:
        raise RuntimeError(f"Annotation collection '{collection_name}' is unavailable.")

    cursor = collection.find(query)
    if limit is not None:
        cursor = cursor.limit(limit)

    async for document in cursor:
        stats.scanned += 1
        regest_id = str(document.get("regest_id") or "")
        raw_regest = await _get_raw_regest(regest_id)
        if not raw_regest:
            stats.missing_raw_regest += 1
            logger.warning("Skipping %s: raw regest not found.", regest_id)
            continue

        normalized_subentry_entities = _normalize_subentry_entities(
            document.get("subentry_entities") or [],
            total_subentries=len(raw_regest.subentries),
            subentry_index_base=subentry_index_base,
        )
        result = apply_regest_annotation_spans(
            header_text=raw_regest.header,
            subentry_texts=raw_regest.subentries,
            header_entities=document.get("header_entities") or [],
            subentry_entities=normalized_subentry_entities,
        )

        stats.inferred_entities += result.inferred_count
        stats.already_valid_entities += result.already_valid_count
        stats.omitted_entities += len(result.omitted)
        if result.omitted:
            stats.unresolved.extend(_unresolved_reports(document, result.omitted))

        next_header_entities = result.header_entities
        next_subentry_entities = result.subentry_entities
        if next_header_entities == (
            document.get("header_entities") or []
        ) and next_subentry_entities == (document.get("subentry_entities") or []):
            stats.unchanged += 1
            continue

        if write:
            update_result = await collection.update_one(
                {"_id": document["_id"]},
                {
                    "$set": {
                        "header_entities": next_header_entities,
                        "subentry_entities": next_subentry_entities,
                    }
                },
            )
            if update_result.modified_count:
                stats.updated += 1
            else:
                stats.unchanged += 1
        else:
            stats.would_update += 1

    return stats


def _positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("value must be positive")
    return parsed


def _normalize_subentry_entities(
    entities: list[Any],
    *,
    total_subentries: int,
    subentry_index_base: str,
) -> list[dict[str, Any]]:
    if subentry_index_base == "auto":
        return normalize_subentry_entities(
            entities,
            target_base=0,
            total_subentries=total_subentries,
        )

    normalized_entities: list[dict[str, Any]] = []
    shift = -1 if subentry_index_base == "one" else 0
    for entity in entities:
        entity_dict = _entity_dict(entity)
        index = entity_dict.get("subentry_index")
        if isinstance(index, bool) or not isinstance(index, int):
            normalized_entities.append(entity_dict)
            continue
        entity_dict["subentry_index"] = max(index + shift, 0)
        normalized_entities.append(entity_dict)
    return normalized_entities


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Backfill start/end spans on legacy annotation documents. "
            "Dry-run is the default; pass --write to update MongoDB."
        )
    )
    parser.add_argument(
        "--branch",
        action="append",
        help=(
            "Ontology branch whose annotation collection should be updated. "
            "Can be passed multiple times. Defaults to main if no branch or "
            "collection is given."
        ),
    )
    parser.add_argument(
        "--collection",
        action="append",
        help="Annotation collection name to update. Can be passed multiple times.",
    )
    parser.add_argument(
        "--db-name",
        default=DEFAULT_DB_NAME,
        help=f"MongoDB database name. Defaults to {DEFAULT_DB_NAME}.",
    )
    parser.add_argument(
        "--regest-id",
        action="append",
        help="Restrict to a regest id. Can be passed multiple times.",
    )
    parser.add_argument(
        "--version",
        action="append",
        help="Restrict to an annotation version. Can be passed multiple times.",
    )
    parser.add_argument(
        "--limit",
        type=_positive_int,
        help="Maximum number of documents to scan per collection.",
    )
    parser.add_argument(
        "--subentry-index-base",
        choices=("auto", "zero", "one"),
        default="auto",
        help=(
            "How stored subentry_index values should be interpreted before writing. "
            "Defaults to auto, using the application's existing heuristic."
        ),
    )
    parser.add_argument(
        "--report-json",
        type=pathlib.Path,
        help="Optional path for a JSON report with counts and unresolved entities.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Write updates to MongoDB. Without this flag the script only reports changes.",
    )
    return parser.parse_args(argv)


def _print_stats(stats: list[CollectionBackfillStats], *, write: bool) -> None:
    action_label = "updated" if write else "would update"
    for item in stats:
        logger.info(
            (
                "%s: scanned=%s unchanged=%s %s=%s inferred_entities=%s "
                "already_valid_entities=%s omitted_entities=%s missing_raw_regest=%s"
            ),
            item.collection,
            item.scanned,
            item.unchanged,
            action_label,
            item.updated if write else item.would_update,
            item.inferred_entities,
            item.already_valid_entities,
            item.omitted_entities,
            item.missing_raw_regest,
        )


async def _run(args: argparse.Namespace) -> list[CollectionBackfillStats]:
    collections = await _resolve_collections(args)
    query = _build_query(args)
    logger.info(
        "%s annotation span backfill for collections=%s query=%s",
        "Running" if args.write else "Dry-running",
        collections,
        query or "{}",
    )
    stats: list[CollectionBackfillStats] = []
    for collection_name in collections:
        stats.append(
            await _backfill_collection(
                db_name=args.db_name,
                collection_name=collection_name,
                query=query,
                limit=args.limit,
                write=args.write,
                subentry_index_base=args.subentry_index_base,
            )
        )
    return stats


async def _run_and_close(args: argparse.Namespace) -> list[CollectionBackfillStats]:
    try:
        return await _run(args)
    finally:
        await _close_mongo_client()


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    args = _parse_args(argv or sys.argv[1:])

    stats = asyncio.run(_run_and_close(args))
    _print_stats(stats, write=args.write)
    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        args.report_json.write_text(
            json.dumps([asdict(item) for item in stats], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info("Wrote report to %s", args.report_json)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# for usage instructions see docs/annotation-spans.md
