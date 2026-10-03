"""Validate a pinned local ontology bundle using the shared offline checker.

Usage: python scripts/check_datamodel.py job.json
All RDF paths in job.json are relative to its directory and carry SHA-256 digests.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.datamodel.validation.checker import run_check
from datamodel_workflow.runtime.validation_inputs import load_validation_job
from datamodel_workflow.core.errors import InvalidRequest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "job", type=Path, help="JSON input with exact local artifact hashes"
    )
    args = parser.parse_args(argv)
    try:
        value = load_validation_job(args.job)
        report = run_check(value, bounded_executor=run_bounded)
    except InvalidRequest as exc:
        print(
            json.dumps(
                {"code": exc.code, "error": exc.public_message}, ensure_ascii=False
            ),
            file=sys.stderr,
        )
        return 2
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(
        json.dumps(
            {**asdict(report), "blocking": report.blocking},
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return 1 if report.blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
