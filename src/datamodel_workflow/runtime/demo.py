"""Explicitly isolated local sources and scripted completions for the demo.

These are I/O adapters. Recipes, parsing, checks, queue and acceptance remain the
production implementations. Fictional fixtures confer no historical approval.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from collections.abc import Callable
from typing import Any

import yaml
from bson import ObjectId
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter

from datamodel_workflow.core.context import RefType
from datamodel_workflow.datamodel.snapshots.models import PinnedSource, git_blob_sha
from datamodel_workflow.datamodel.snapshots.ports import ResolvedRef
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.pipeline.context import ContextRequest
from datamodel_workflow.steps.kinds.context import OntologyContext
from .snapshot_source import SnapshotSource

DEMO_LOGIN = "demo"
DEMO_PASSWORD = "fictional-demo-password"
DEMO_USER_ID = ObjectId("00000000000000000000de01")
REPOSITORY = "demo/fictional"
NAMESPACE = "https://example.test/fictional/"


def demo_root() -> Path | None:
    """Only an explicit opt-in selects local source adapters."""
    value = os.environ.get("DMW_DEMO_ROOT")
    return Path(value).resolve() if value else None


def _commit(root: Path) -> str:
    files = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(root.iterdir())
        if path.is_file()
    }
    return hashlib.sha1(json.dumps(files, sort_keys=True).encode()).hexdigest()


class DemoSnapshotSource(SnapshotSource):
    """Read only the explicitly installed fictional source directory."""

    def __init__(self, cache: Any, root: Path) -> None:
        self.cache = cache
        self.root = root.resolve()
        self.commit = _commit(root)

    def resolve_ref(
        self,
        repository: str,
        ref_type: RefType,
        ref_name: str,
        *,
        allow_stale: bool = False,
    ) -> ResolvedRef:
        if repository != REPOSITORY or ref_type != "commit" or ref_name != self.commit:
            raise ValueError("Demo sources require the exact fictional source revision")
        return ResolvedRef(repository, ref_type, ref_name, self.commit, "verified")

    def read_pinned_file(
        self, repository: str, commit_sha: str, path: str
    ) -> PinnedSource:
        self.resolve_ref(repository, "commit", commit_sha)
        if _commit(self.root) != self.commit:
            raise ValueError("Installed fictional source bytes changed after pinning")
        selected = (self.root / path).resolve()
        if selected.parent != self.root:
            raise ValueError("Demo source path is outside its fixture directory")
        raw = selected.read_bytes()
        source = PinnedSource(
            repository=repository,
            commit_sha=commit_sha,
            path=path,
            content=raw,
            expected_blob_sha=git_blob_sha(raw),
        )
        self.cache.put_source(source)
        return source

    def last_pinned_file_change(
        self, repository: str, commit_sha: str, path: str
    ) -> str | None:
        self.read_pinned_file(repository, commit_sha, path)
        return None


def prepare_demo_sources(root: Path) -> dict[str, Any]:
    """Install fictional bytes and return ordinary application configuration."""
    from importlib import resources

    root.mkdir(parents=True, exist_ok=True)
    files = {
        "fictional.ttl": f"@prefix ex: <{NAMESPACE}> . @prefix owl: <http://www.w3.org/2002/07/owl#> . ex:ontology a owl:Ontology . ex:Person a owl:Class . ex:name a owl:DatatypeProperty .",
        "guidelines.md": "# Fictional demo guidelines\n### Kategorie: Actor\n#### Label: Person\nExact names in the fictional source only.\n",
        "cqs.json": json.dumps(
            {"schema_version": 1, "module_id": "fictional", "cqs": []}
        ),
    }
    for name in ("annotation", "ner_opa"):
        files[f"{name}.yaml"] = (
            resources.files("datamodel_workflow.generation")
            .joinpath(f"prompt_sets/{name}_recipe.yaml")
            .read_text(encoding="utf-8")
        )
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    commit = _commit(root)

    def source(path: str) -> dict[str, str]:
        return {
            "repository": REPOSITORY,
            "ref_type": "commit",
            "ref_name": commit,
            "path": path,
        }

    return {
        "project": {
            "project_id": "fictional-demo",
            "corpus_id": "fictional-demo",
            "corpus_adapter": "versioned",
            "corpus_presentation": {
                "default_locale": "en",
                "locales": {
                    "en": {"corpus_name": "Fictional demo"},
                    "de": {
                        "corpus_name": "Fiktive Beispiele",
                        "document_singular": "Dokument",
                        "document_plural": "Dokumente",
                    },
                },
            },
            "connection_policy": {
                "allowed_routes": ["installation", "personal", "local"]
            },
            "corpus_imports": {"enabled": True},
            "corpus_policy": {
                "read_user_ids": [str(DEMO_USER_ID)],
                "edit_user_ids": [str(DEMO_USER_ID)],
            },
        },
        "workflow": {
            "prompt_source": source("annotation.yaml"),
            "knowledge": {
                "modules": [
                    {
                        "module_id": "fictional",
                        "ontology_iri": NAMESPACE + "ontology",
                        "repository": REPOSITORY,
                        "path": "fictional.ttl",
                        "owned_namespaces": [NAMESPACE],
                    }
                ]
            },
            "modelling": {
                "target_module_id": "fictional",
                "prompt_source": source("ner_opa.yaml"),
            },
            "feedback_limit": 0,
            "request_token_budget": 100000,
        },
        "snapshot_catalog": {
            "root_module_ids": ["fictional"],
            "modules": [
                {
                    "module_id": "fictional",
                    "ontology_iri": NAMESPACE + "ontology",
                    "tbox": source("fictional.ttl"),
                    "artifacts": [
                        {"role": "guidelines", "source": source("guidelines.md")},
                        {"role": "cqs", "source": source("cqs.json")},
                    ],
                }
            ],
        },
    }


def write_demo_settings(path: Path) -> None:
    from datamodel_workflow.runtime.settings.application import (
        load_application_settings,
    )

    settings = load_application_settings(
        overrides=prepare_demo_sources(path.parent / "source"),
        config_files=[],
        environ={},
    )
    path.write_text(yaml.safe_dump(settings.model_dump(mode="json")), encoding="utf-8")


async def bootstrap_demo_user(database: Any) -> str:
    """Provision the sole auth prerequisite, never workflow state."""
    from argon2 import PasswordHasher
    from datetime import UTC, datetime
    from datamodel_workflow.runtime.settings.deployment import load_database_settings
    from urllib.parse import urlsplit

    uri = load_database_settings().uri
    if uri is None or urlsplit(uri.get_secret_value()).hostname not in {
        "127.0.0.1",
        "localhost",
        "::1",
    }:
        raise ValueError("Demo bootstrap requires loopback MongoDB")

    if demo_root() is None or not database.name.startswith(
        ("dmw_demo_disposable", "dmw_test_disposable_")
    ):
        raise ValueError("Demo user bootstrap requires an isolated demo database")
    now = datetime.now(UTC)
    await database["users"].update_one(
        {"_id": DEMO_USER_ID},
        {
            "$set": {"email": "demo@example.org", "email_lc": "demo@example.org"},
            "$setOnInsert": {
                "username": DEMO_LOGIN,
                "username_lc": DEMO_LOGIN,
                "password_hash": PasswordHasher().hash(DEMO_PASSWORD),
                "permission_level": 1,
                "email_verified": True,
                "created_at": now,
                "updated_at": now,
            },
        },
        upsert=True,
    )
    return str(DEMO_USER_ID)


def _render_demo_replies(recipe_id: str, document: Any) -> list[str]:
    from string import Template

    root = demo_root()
    if root is None:
        raise ValueError("Scripted demo adapter is not installed")
    name = document.text.split()[0]
    values = {
        "name": "Absent invented name"
        if "invalid" in document.document.document_id
        else name,
        "source_id": document.source_id,
        "segment_id": document.segments[0].segment_id,
        "end": str(len(name)),
        "tbox": (root / "fictional.ttl").read_text(encoding="utf-8"),
    }
    scripts = json.loads(
        Path(__file__).with_name("demo_replies.json").read_text(encoding="utf-8")
    )["scripts"]
    replies = []
    for script in scripts[recipe_id]:
        try:
            payload = json.loads(script)
        except json.JSONDecodeError:
            replies.append(Template(script).substitute(values))
            continue

        def render(value: Any) -> Any:
            if isinstance(value, dict):
                return {key: render(item) for key, item in value.items()}
            if isinstance(value, list):
                return [render(item) for item in value]
            if isinstance(value, str):
                return (
                    int(values["end"])
                    if value == "${end}"
                    else Template(value).substitute(values)
                )
            return value

        replies.append(json.dumps(render(payload)))
    return replies


def scripted_completion(
    prepared: PreparedRun, completed_calls: int = 0
) -> CompletionService:
    """Render an installed canned transcript; ordinary checks decide validity."""
    replies = _render_demo_replies(prepared.recipe.id, prepared.documents[0])
    return CompletionService(
        MockAdapter(
            [
                CompletionResponse(message=Message(role="assistant", content=reply))
                for reply in replies[completed_calls:]
            ]
        )
    )


def freeze_demo_expectations(
    context: OntologyContext, request: ContextRequest
) -> OntologyContext:
    """Supply authored fixture oracles, frozen with the exact fictional source."""
    from dataclasses import replace
    from datamodel_workflow.datamodel.design.proposals import (
        PlanProposal,
        ModelProposal,
        proposal_revision,
    )
    from datamodel_workflow.datamodel.validation.models import ExpectedAnswer

    if demo_root() is None:
        return context
    fixture = json.loads(
        Path(__file__).with_name("demo_replies.json").read_text(encoding="utf-8")
    )["expectations"].get(request.step.id)
    if fixture is None:
        return context
    replies = _render_demo_replies(fixture["recipe"], request.documents[0])
    plan = PlanProposal.model_validate_json(replies[fixture["plan_reply"]])
    model = ModelProposal.model_validate_json(replies[fixture["model_reply"]])
    revision = proposal_revision(plan, model)
    expected = {
        f"proposal:{revision}:{fixture['question_id']}": ExpectedAnswer(
            fixture["reviewed_revision"], ask=fixture["ask"]
        )
    }
    return context.model_copy(
        update={"base": replace(context.base, current_sample_expectations=expected)}
    )


def demo_completion_factory() -> (
    Callable[[PreparedRun, int], CompletionService | None] | None
):
    """Select adapters at composition; ordinary deployments retain GTA selection."""
    if demo_root() is None:
        return None

    def completion(
        prepared: PreparedRun, completed_calls: int
    ) -> CompletionService | None:
        return (
            scripted_completion(prepared, completed_calls)
            if prepared.selection and prepared.selection.provider == "test"
            else None
        )

    return completion
