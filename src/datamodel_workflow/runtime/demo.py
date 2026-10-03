"""Explicitly isolated local sources and scripted completions for the demo.

These are I/O adapters. Recipes, parsing, checks, queue and acceptance remain the
production implementations. Fictional fixtures confer no historical approval.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from collections.abc import Callable
from typing import Any

import yaml
from bson import ObjectId
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter

from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.pipeline.context import ContextRequest
from datamodel_workflow.steps.kinds.context import OntologyContext

DEMO_LOGIN = "demo"
DEMO_PASSWORD = "fictional-demo-password"
DEMO_USER_ID = ObjectId("00000000000000000000de01")
REPOSITORY = "HisQu/fictional-demo"
NAMESPACE = "https://example.test/fictional/"


def demo_root() -> Path | None:
    """Only an explicit opt-in selects local source adapters."""
    value = os.environ.get("DMW_DEMO_ROOT")
    return Path(value).resolve() if value else None


def prepare_demo_sources(root: Path) -> dict[str, Any]:
    """Install fictional bytes and return ordinary application configuration."""
    from importlib import resources
    from rdflib.namespace import OWL, RDF, RDFS
    from datamodel_workflow.provenance.recorded_events import (
        PROVENANCE_SERIALIZER_SHA256,
        PROVENANCE_SERIALIZER_VERSION,
        PROVENANCE_TERM_ROLES,
    )
    from .demo_sources.git import initialize_demo_repository

    root.mkdir(parents=True, exist_ok=True)
    files = json.loads(Path(__file__).with_name("demo_replies.json").read_text())[
        "source_files"
    ]
    files["provenance.ttl"] = (
        f"<{NAMESPACE}provenance> a <{OWL.Ontology}> .\n"
        + "\n".join(
            f"<{iri}> a <{RDFS.Datatype if role.startswith('xsd:') else OWL.Class if role.split(':')[1][0].isupper() else RDF.Property}> ."
            for role, iri in sorted(PROVENANCE_TERM_ROLES.items())
        )
        + "\n"
    )
    files["provenance-mapping.json"] = json.dumps(
        {
            "version": 1,
            "revision": "fictional-symbolic-mapping-v1",
            "serializer": PROVENANCE_SERIALIZER_VERSION,
            "serializer_sha256": PROVENANCE_SERIALIZER_SHA256,
            "term_roles": PROVENANCE_TERM_ROLES,
        }
    )
    for name in ("annotation", "ner_opa", "extraction"):
        files[f"{name}.yaml"] = (
            resources.files("datamodel_workflow.generation")
            .joinpath(f"prompt_sets/{name}_recipe.yaml")
            .read_text(encoding="utf-8")
        )
    commit = initialize_demo_repository(
        root,
        {name: text.encode("utf-8") for name, text in files.items()},
        repository=REPOSITORY,
    )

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
            "prompt_write_branch": "main",
            "publication_repository": REPOSITORY,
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
                "target_shapes_path": "shapes.ttl",
                "target_cqs_path": "cqs.json",
                "prompt_source": source("ner_opa.yaml"),
            },
            "extraction": {
                "prompt_source": source("extraction.yaml"),
                "acceptance_policy_source": source("acceptance-policy.json"),
                "provenance_mapping_source": source("provenance-mapping.json"),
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
                        {"role": "labels", "source": source("labels.txt")},
                        {"role": "shapes", "source": source("shapes.ttl")},
                        {"role": "cqs", "source": source("cqs.json")},
                    ],
                },
                {
                    "module_id": "provenance",
                    "ontology_iri": NAMESPACE + "provenance",
                    "tbox": source("provenance.ttl"),
                },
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


def _render_demo_replies(
    kinds: tuple[str, ...],
    document: SourceDocument,
    *,
    apply_failure_profiles: bool = True,
) -> list[str]:
    from string import Template

    if demo_root() is None:
        raise ValueError("Scripted demo adapter is not installed")
    fixtures = json.loads(
        Path(__file__).with_name("demo_replies.json").read_text(encoding="utf-8")
    )
    name = document.text.split()[0]
    values = {
        "annotation_name": name,
        "name": name,
        "source_id": document.source_id,
        "segment_id": document.segments[0].segment_id,
        "end": str(len(name)),
        "source_end": str(len(document.text)),
        "source_quote": document.text,
        "tbox": fixtures["source_files"]["fictional.ttl"],
        "shapes": fixtures["source_files"]["shapes.ttl"],
        "unsupported_assertion": "",
    }
    profile = (
        fixtures["document_profiles"].get(document.document.document_id, {})
        if apply_failure_profiles
        else {}
    )
    replies = []
    for kind in kinds:
        script_values = {
            **values,
            **{
                key: Template(value).substitute(values)
                for key, value in profile.get(kind, {}).items()
            },
        }
        script = fixtures["scripts"][kind]
        try:
            payload = json.loads(script)
        except json.JSONDecodeError:
            replies.append(Template(script).substitute(script_values))
            continue

        def render(value: Any, replacements: dict[str, str] = script_values) -> Any:
            if isinstance(value, dict):
                return {key: render(item, replacements) for key, item in value.items()}
            if isinstance(value, list):
                return [render(item, replacements) for item in value]
            if isinstance(value, str):
                return (
                    int(replacements[value[2:-1]])
                    if value in {"${end}", "${source_end}"}
                    else Template(value).substitute(replacements)
                )
            return value

        replies.append(json.dumps(render(payload)))
    return replies


def scripted_completion(
    prepared: PreparedRun, completed_calls: int = 0
) -> CompletionService:
    """Render an installed canned transcript; ordinary checks decide validity."""
    from datamodel_workflow.steps.kinds.installed import REGISTRY

    kinds = tuple(
        step.kind for step in prepared.steps if REGISTRY.get(step.kind).mode == "ai"
    )
    replies = _render_demo_replies(kinds, prepared.documents[0])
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
    # A declared fault cannot author an oracle for its own bad proposal. This
    # fixture oracle covers only the independently authored fault-free bytes;
    # arbitrary human changes retain another proposal revision and do not pass it.
    replies = _render_demo_replies(
        tuple(fixture["reply_kinds"]),
        request.documents[0],
        apply_failure_profiles=False,
    )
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
