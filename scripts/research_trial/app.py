"""Developer-only DMW app with prompt routes backed by isolated local Git."""

from __future__ import annotations

import os
from pathlib import Path

from datamodel_workflow.app import app, application_settings
from datamodel_workflow.routes.prompts import create_prompt_router
from datamodel_workflow.runtime.snapshots import get_snapshot_source

from .git import BRANCH, REPOSITORY, LocalPromptGit


def _install() -> None:
    trial_root = Path(__file__).resolve().parents[2] / ".local" / "research-trial"
    expected = trial_root / "repository"
    supplied = os.environ.get("RESEARCH_TRIAL_GIT_REPO", "")
    if (
        not supplied
        or trial_root.resolve() != trial_root.absolute()
        or Path(supplied).resolve() != expected.absolute()
    ):
        raise RuntimeError("research trial requires its isolated .local Git repository")
    if os.environ.get("MONGO_DB") != "dmw_research_trial":
        raise RuntimeError("research trial requires its isolated Mongo database")
    if application_settings.workflow.prompt_write_branch != BRANCH:
        raise RuntimeError("research-trial prompt write branch must be main")
    annotation = application_settings.workflow.prompt_source
    modelling = (
        application_settings.workflow.modelling.prompt_source
        if application_settings.workflow.modelling
        else None
    )
    if any(
        source is None or source.repository != REPOSITORY or source.ref_type != "commit"
        for source in (annotation, modelling)
    ):
        raise RuntimeError(
            "research-trial prompts must be pinned to the local fixture repository"
        )
    git = LocalPromptGit(expected, get_snapshot_source().cache)
    app.router.routes[:] = [
        route
        for route in app.router.routes
        if not (
            getattr(route, "path", "").startswith("/api/prompt-sets")
            or getattr(getattr(route, "original_router", None), "prefix", "")
            == "/api/prompt-sets"
        )
    ]
    app.include_router(
        create_prompt_router(
            default_source=annotation,
            modelling_source=modelling,
            corpus_search_policy=(
                application_settings.workflow.modelling.corpus_search
                if application_settings.workflow.modelling
                else None
            ),
            write_branch=BRANCH,
            reader=git.read,
            lister=git.list,
            writer=git.write,
            date_reader=git.last_changed_at,
        )
    )
    app.openapi_schema = None


_install()
