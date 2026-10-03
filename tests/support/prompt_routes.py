"""Prompt-route app with injected Git I/O and explicit test account identity."""

from fastapi import FastAPI, Header

from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.datamodel_snapshots.models import SourceRequest
from datamodel_workflow.routes.prompts import create_prompt_router


def app_with_git(
    reader,
    writer,
    *,
    write_branch="main",
    lister=None,
    date_reader=None,
    installed_sources=(),
):
    app = FastAPI()

    async def authorized(x_test_owner: str = Header(default="alice")):
        return {"_id": x_test_owner}

    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_prompt_router(
            default_source=SourceRequest(
                "HisQu/Prompts",
                "commit",
                "a" * 40,
                "prompts/default.yaml",
            ),
            modelling_source=SourceRequest(
                "HisQu/Models",
                "commit",
                "c" * 40,
                "prompts/modelling.yaml",
            ),
            write_branch=write_branch,
            installed_sources=installed_sources,
            reader=reader,
            writer=writer,
            **({"lister": lister} if lister is not None else {}),
            date_reader=date_reader or (lambda source: None),
        )
    )
    return app
