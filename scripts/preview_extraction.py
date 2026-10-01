"""Replay one supplied extraction reply through the real draft executor/checker.

Usage: python scripts/preview_extraction.py job.json --response-file reply.json
The fixture reply is local, so this command needs no provider key or service.
It verifies mechanics only: it neither releases a model nor accepts corpus data.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from gta.completion import (
    CompletionResponse,
    CompletionService,
    Message,
    MockAdapter,
    RetryPolicy,
)
from pydantic import TypeAdapter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.extraction.engine import run_extraction
from datamodel_workflow.extraction.models import ExtractionResult
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.validation.local_inputs import (
    read_local_bytes,
    validation_from_job,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument(
        "--response-file",
        required=True,
        help="JSON model reply, relative to the job directory",
    )
    args = parser.parse_args(argv)
    try:
        job = json.loads(args.job.read_text(encoding="utf-8"))
        base = args.job.resolve().parent
        candidate = prepare_candidate(
            prompt_source=PromptSource.model_validate(job["prompt"]["source"]),
            prompt_text=read_local_bytes(base, job["prompt"]["path"]).decode("utf-8"),
            contract=validation_from_job(job["contract"], base),
        )
        source = SourceDocument.model_validate_json(json.dumps(job["source"]))
        reply = read_local_bytes(base, args.response_file).decode("utf-8")
        service = CompletionService(
            MockAdapter(
                [CompletionResponse(message=Message(role="assistant", content=reply))]
            ),
            policy=RetryPolicy(max_attempts=1),
        )
        prepared = prepare_extraction(
            candidate,
            source=source,
            intent=job["intent"],
            selection=CompletionSelection(provider="test", model="test"),
        )
        result = asyncio.run(
            run_extraction(prepared, service=service, bounded_executor=run_bounded)
        )
    except InvalidRequest as error:
        print(
            json.dumps(
                {"code": error.code, "error": error.public_message}, ensure_ascii=False
            ),
            file=sys.stderr,
        )
        return 2
    except (KeyError, TypeError, ValueError, OSError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2
    payload = TypeAdapter(ExtractionResult).dump_python(result, mode="json")
    print(
        json.dumps(
            {
                "authority": "draft",
                "release_eligible": False,
                "source_trust": "local_supplied_unverified",
                "provider_called": False,
                "result": payload,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 0 if result.report.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
