"""Generate concrete thread HTTP contracts without starting the application."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Never
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "frontend/src/threads/api.generated.ts"
# Match the existing isolated npm compiler execution, without changing CRA peers.
GENERATOR = "openapi-typescript@7.13.0"
COMPILER = "typescript@5.9.3"


async def unavailable(*args: object, **kwargs: object) -> Never:
    raise AssertionError("Schema generation must not execute application services")


def unavailable_sync(*args: object, **kwargs: object) -> Never:
    raise AssertionError("Schema generation must not execute application services")


class UnavailableGit:
    head = commit = advance = tag = create_tag = staticmethod(unavailable_sync)


def thread_schema() -> dict[str, object]:
    # Vendor imports otherwise discover .env files. Schema defaults and metadata
    # must not depend on local application settings or credentials.
    with patch.dict(os.environ, {"PYTHON_DOTENV_DISABLED": "1"}, clear=True):
        sys.path.insert(0, str(ROOT / "src"))
        from fastapi import FastAPI, Response
        from fastapi.routing import APIRoute
        from datamodel_workflow.routes.pipeline import create_pipeline_router
        from datamodel_workflow.routes.recipe_editor import create_recipe_editor_router
        from datamodel_workflow.routes.cq_capture import create_cq_capture_router
        from datamodel_workflow.routes.researchspace import create_researchspace_router
        from datamodel_workflow.routes.result_grants import create_result_grants_router
        from datamodel_workflow.routes.project_settings import (
            create_project_settings_router,
        )
        from datamodel_workflow.http_transport.auth_dependencies import get_current_user
        from datamodel_workflow.projects.config import ProjectConfig
        from datamodel_workflow.routes.thread_batches import create_batch_router
        from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
        from datamodel_workflow.routes.thread_publishing import PublicationTarget
        from datamodel_workflow.routes.threads import create_thread_router

        app = FastAPI(title="Thread API", version="1")
        app.include_router(
            create_thread_router(
                project_id="schema",
                service_factory=unavailable,
                check_branch=unavailable,
                publication=PublicationTarget(
                    repository="schema",
                    git=UnavailableGit(),
                    operations_factory=unavailable_sync,
                ),
                export_service_factory=unavailable,
            )
        )
        app.include_router(
            create_batch_router(
                project_id="schema",
                service_factory=unavailable,
                check_branch=unavailable,
            )
        )
        app.include_router(
            create_pipeline_router(
                service_factory=unavailable,
                scope=thread_scope_dependency(project_id="schema"),
            )
        )
        app.include_router(
            create_recipe_editor_router(
                service_factory=unavailable,
                layout_factory=unavailable,
                scope=thread_scope_dependency(project_id="schema"),
            )
        )
        app.include_router(
            create_cq_capture_router(project_id="schema", service_factory=unavailable)
        )
        app.include_router(
            create_researchspace_router(
                projects={"schema": ProjectConfig(project_id="schema")},
                exports=unavailable,
            )
        )
        app.include_router(
            create_result_grants_router(
                service_factory=unavailable,
                scope=thread_scope_dependency(project_id="schema"),
            )
        )
        app.include_router(
            create_project_settings_router(
                service_factory=unavailable, authenticated=get_current_user
            )
        )
        for route in app.routes:
            if isinstance(route, APIRoute) and route.response_model is None:
                if route.response_class is not Response:
                    raise AssertionError(
                        f"Missing concrete response model: {route.path}"
                    )
                binary = (
                    route.responses.get(200, {})
                    .get("content", {})
                    .get("application/zip", {})
                    .get("schema")
                )
                if binary != {"type": "string", "format": "binary"}:
                    raise AssertionError(
                        f"Missing binary response contract: {route.path}"
                    )
        return app.openapi()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if committed types drift"
    )
    args = parser.parse_args()
    npm = shutil.which("npm")
    if npm is None:
        parser.error("Node.js and npm are required")
    with TemporaryDirectory(prefix="dmw-thread-api-") as temporary:
        schema = Path(temporary) / "schema.json"
        generated = Path(temporary) / "api.generated.ts"
        schema.write_text(json.dumps(thread_schema(), sort_keys=True), encoding="utf-8")
        subprocess.run(
            [
                npm,
                "exec",
                "--yes",
                f"--package={GENERATOR}",
                f"--package={COMPILER}",
                "--",
                "openapi-typescript",
                str(schema),
                "--output",
                str(generated),
                "--alphabetize",
                "--default-non-nullable",
                "false",
            ],
            cwd=ROOT / "frontend",
            check=True,
        )
        content = generated.read_text(encoding="utf-8")
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != content:
            print(
                "Thread API types drifted; run python scripts/generate_thread_api.py",
                file=sys.stderr,
            )
            return 1
        print("Thread API types match mounted FastAPI contracts")
    else:
        OUTPUT.write_text(content, encoding="utf-8")
        print(f"Generated {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
