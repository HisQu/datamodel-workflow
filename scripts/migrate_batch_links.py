"""Explicit bounded upgrade of parent references in the configured DMW database."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from datamodel_workflow.env import load_application_runtime
from datamodel_workflow.runtime.generation import thread_service
from datamodel_workflow.threads.batches import BatchService
from datamodel_workflow.threads.discovery import HISTORY_PAGE_SIZE, HISTORY_PAGE_LIMIT


async def run(database: str, after: str, limit: int, apply: bool) -> None:
    settings = load_application_runtime()
    if os.environ.get("MONGO_DB", "UserData") != database:
        raise ValueError(
            "The configured DMW database differs from the explicit migration target."
        )
    from MongoDBAPI.database_connector import close_mongo_client

    try:
        batches = BatchService(
            await thread_service(settings),
            max_batch_documents=settings.workflow.max_batch_documents,
        )
        if apply:
            await batches.ensure_indexes()
        print(
            json.dumps(
                await batches.migrate_links(after=after, limit=limit, apply=apply)
            )
        )
    finally:
        await close_mongo_client()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        required=True,
        help="Expected configured DMW database name; mismatches stop before connecting.",
    )
    parser.add_argument(
        "--after",
        default="",
        help="Continue after the previous receipt's next_after batch ID.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=HISTORY_PAGE_SIZE,
        help=f"Manifests per bounded invocation (maximum {HISTORY_PAGE_LIMIT}).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write parent links; without this flag only validate and report.",
    )
    args = parser.parse_args()
    asyncio.run(run(args.database, args.after, args.limit, args.apply))


if __name__ == "__main__":
    main()
