"""The data model page's import line, read as an upstream import reads it, and, when asked, what
importing it would do (#289): a dry run read as the import's review reads its head, so it lives
with the review routes, whose bodies it shows (module B's `UpstreamPreviews`).

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from dmw.accounts import Action
from dmw.api.problem_responses import storage_low_documentation
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.api.routes.content.project_content.ontology import ModelVersion
from dmw.api.routes.content.project_content.ontology_bodies import UpstreamVersionLineBody
from dmw.api.routes.content.reviews.upstream_preview_bodies import (
    UpstreamPreviewBody,
    UpstreamVersionReadBody,
)
from dmw.kernel.ids import ProjectId

upstream_imports_router = APIRouter(tags=["ontology"])


@upstream_imports_router.post(
    "/projects/{project_id}/content/ontology/upstream-version",
    summary="The repository and branch, tag or commit a line names, as the import of the "
    "pinned modules reads it",
    description="Any usual form of a repository address or link (`version_references`), "
    "completed from the pins at the model version. `repository_reference_unreadable` names "
    "the part it can't read; `invalid_value` says what the pins leave open. A read: the line "
    "goes in the body, since a pasted address may hold a credential. With `preview`, also "
    "what importing it would do, a dry run (#289): the version is read as the import Run "
    "would, through the caller's own grants, and the change set it would propose is read as "
    "its review would read it, without proposing or storing anything; that needs "
    "`propose_change`, as starting the import does, and is refused as the import would be.",
    responses={**CONTENT_READ_RESPONSES, 507: storage_low_documentation()},
)
async def read_upstream_version(
    project_id: str,
    caller: Caller,
    body: UpstreamVersionLineBody,
    version: ModelVersion = None,
    *,
    preview: Annotated[
        bool, Query(description="Also say what importing it would do (a dry run).")
    ] = False,
) -> UpstreamVersionReadBody:
    project = ProjectId.parse(project_id)
    await caller.require(Action.PROPOSE_CHANGE if preview else Action.READ_PROJECT, project)
    model_version = await caller.model_version(project, version)
    understood = await caller.content.upstream_imports.requested(model_version, body.named)
    read = UpstreamVersionReadBody.of(understood)
    if not preview:
        return read
    dry_run = await caller.content.upstream_previews.preview(
        project, model_version, body.named, person=caller.principal.user_id
    )
    return read.model_copy(update={"preview": UpstreamPreviewBody.of(dry_run)})
