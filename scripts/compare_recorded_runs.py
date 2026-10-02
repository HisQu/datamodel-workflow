"""Compare two exported run sets offline; usage and decisions remain recorded facts.

Each input is one UTF-8 recording JSON file or a directory of such files.
Obtain recordings from GET /api/runs/{thread_id}/recording, optionally with run_id.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.pipeline.recording import verified_recorded_results
from datamodel_workflow.pipeline.models import RecordedRun
from datamodel_workflow.steps.kinds.human import AcceptedRecord, Decision
from datamodel_workflow.steps.kinds.installed import REGISTRY


def load_recordings(path: Path) -> tuple[RecordedRun, ...]:
    paths = sorted(path.glob("*.json")) if path.is_dir() else [path]
    if not paths:
        raise InvalidRequest(
            "No recording JSON files found", code="comparison.empty_input"
        )
    return tuple(
        RecordedRun.model_validate_json(source.read_text(encoding="utf-8"))
        for source in paths
    )


def reported_tokens(recording: RecordedRun) -> dict[str, dict[str, int | None]]:
    usage = [
        value
        for checkpoint in recording.checkpoints
        for value in checkpoint.usage_by_call
    ]
    calls = recording.checkpoints[-1].calls_used if recording.checkpoints else None
    result = {}
    for field in ("input_tokens", "output_tokens", "cached_input_tokens"):
        values = [getattr(value, field) for value in usage]
        known = sum(value for value in values if value is not None)
        result[field] = {
            "total": known
            if calls is not None and len(usage) == calls and None not in values
            else None,
            "known_subtotal": known,
            "unknown_calls": max(0, calls - sum(value is not None for value in values))
            if calls is not None
            else None,
        }
    return result


def summarize(recording: RecordedRun) -> dict[str, Any]:
    prepared, checkpoints = recording.prepared, recording.checkpoints
    outcomes, checks = [], []
    previous_calls = 0
    for checkpoint in checkpoints:
        checks.append(
            {
                "step_id": checkpoint.step_id,
                "valid": checkpoint.report.valid,
                "issues": [issue.code for issue in checkpoint.report.issues],
                "provider_calls": checkpoint.calls_used - previous_calls,
                "usage_by_call": [
                    usage.model_dump(mode="json") for usage in checkpoint.usage_by_call
                ],
            }
        )
        previous_calls = checkpoint.calls_used
        if checkpoint.result is None:
            continue
        value = REGISTRY.codec(checkpoint.result.reference.kind).decode(
            checkpoint.result
        )
        if isinstance(value, (Decision, AcceptedRecord)):
            outcomes.append(
                {
                    "step_id": checkpoint.step_id,
                    "type": "decision" if isinstance(value, Decision) else "acceptance",
                    "record": value.model_dump(mode="json"),
                    "actor_mode": checkpoint.actor_mode,
                    "reason": checkpoint.action.reason if checkpoint.action else None,
                    "valid": checkpoint.report.valid,
                }
            )
    return {
        "run_id": prepared.run_id,
        "recipe_sha256": prepared.recipe_sha256,
        "input_sha256": prepared.input_sha256,
        "snapshot": prepared.snapshot.model_dump(mode="json"),
        "selection": prepared.selection.model_dump(mode="json")
        if prepared.selection
        else None,
        "metric_scope": "document" if len(prepared.documents) == 1 else "shared_run",
        "usage_scope": "recorded_checkpoints",
        "documents": [
            source.document.model_dump(mode="json") for source in prepared.documents
        ],
        "provider_calls": checkpoints[-1].calls_used if checkpoints else None,
        "estimated_tokens": checkpoints[-1].estimated_tokens_used
        if checkpoints
        else None,
        "reported_tokens": reported_tokens(recording),
        "checks": checks,
        "outcomes": outcomes,
        "research_grade": None,
    }


def index(recordings: tuple[RecordedRun, ...]) -> dict[DocumentRef, dict[str, Any]]:
    result = {}
    for recording in recordings:
        verified_recorded_results(recording, REGISTRY)
        summary = summarize(recording)
        for source in recording.prepared.documents:
            if source.document in result:
                raise InvalidRequest(
                    "Select one attempt per exact document in each variant",
                    code="comparison.ambiguous_document",
                )
            result[source.document] = summary
    return result


def compare(
    baseline: tuple[RecordedRun, ...], variant: tuple[RecordedRun, ...]
) -> dict[str, Any]:
    left, right = index(baseline), index(variant)
    return {
        "pairs": [
            {
                "document": document.model_dump(mode="json"),
                "paired": document in left and document in right,
                "baseline": left.get(document),
                "variant": right.get(document),
            }
            for document in sorted(
                left.keys() | right.keys(), key=lambda item: item.model_dump_json()
            )
        ]
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("variant", type=Path)
    args = parser.parse_args(argv)
    try:
        recordings = [load_recordings(path) for path in (args.baseline, args.variant)]
        report = compare(*recordings)
    except (
        OSError,
        UnicodeError,
        ValueError,
        InvalidRequest,
        IntegrityViolation,
    ) as error:
        print(
            json.dumps(
                {"error": getattr(error, "code", "comparison.invalid_recording")}
            )
        )
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
