"""Schema generation shares route owners without booting configured services."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path


def test_application_schema_is_isolated_and_preserves_concrete_wire_contracts():
    root = Path(__file__).resolve().parents[2]
    code = """
import json
import os
import sys

def deny_effects(event, args):
    if event == "socket.connect":
        raise AssertionError("Schema generation attempted a connection")
    if event == "open" and str(args[0]).lower().endswith(".env"):
        raise AssertionError("Schema generation attempted to read credentials")

sys.addaudithook(deny_effects)
before = dict(os.environ)
from scripts.generate_thread_api import application_schema
schema = application_schema()
assert dict(os.environ) == before
assert schema == application_schema()
assert "datamodel_workflow.app" not in sys.modules
assert "datamodel_workflow.runtime.settings.bootstrap" not in sys.modules
assert "PRIVATE_SCHEMA_SENTINEL" not in json.dumps(schema)
print(json.dumps(schema))
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=root,
        env={
            **os.environ,
            "JWT_SECRET_KEY": "PRIVATE_SCHEMA_SENTINEL",
            "MONGO_URI": "mongodb://PRIVATE_SCHEMA_SENTINEL",
        },
        check=True,
        capture_output=True,
        text=True,
    )
    schema = json.loads(result.stdout)
    models = schema["components"]["schemas"]
    thread = models["PublicThreadView"]
    assert {
        "_id",
        "project_id",
        "owner_id",
        "lane",
        "current_attempt_id",
        "created_at",
        "updated_at",
        "revision",
    } <= set(thread["required"])
    assert thread["properties"]["created_at"]["type"] == "string"
    assert thread["properties"]["updated_at"]["type"] == "string"
    assert thread["properties"]["retry_at"]["anyOf"] == [
        {"type": "string"},
        {"type": "null"},
    ]
    assert "work" not in thread["properties"]
    assert models["ThreadEventsView"]["properties"]["items"]["items"] == {
        "$ref": "#/components/schemas/PublicThreadItemView",
    }
    item_bodies = {
        "user_message": ("PublicUserMessageItem", "UserMessageView"),
        "documents": ("PublicDocumentsItem", "DocumentsView"),
        "attempt": ("PublicAttemptItem", "AttemptView"),
        "draft": ("PublicDraftItem", "DraftView"),
        "status": ("PublicStatusItem", "StatusView"),
        "accepted": ("PublicAcceptedItem", "AcceptedView"),
        "model_review": ("PublicModelReviewItem", "ModelReviewView"),
        "cq_review": ("PublicCQReviewItem", "CQReviewView"),
        "artifact_review": ("PublicArtifactReviewItem", "ArtifactReviewView"),
        "extraction_review": ("PublicExtractionReviewItem", "ExtractionReviewView"),
        "stage_checkpoint": ("PublicStageCheckpointItem", "CheckpointView"),
        "stage_review": ("PublicStageReviewItem", "StageReviewView"),
        "carry_forward": ("PublicCarryForwardItem", "CarryForwardView"),
        "compaction": ("PublicCompactionItem", "CompactionView"),
        "recorded_event": ("PublicRecordedEventItem", "RecordedEventView"),
        "run_recording": ("PublicRunRecordingItem", "RunRecordingReferenceView"),
    }
    item = models["PublicThreadItemView"]
    assert item["discriminator"] == {
        "propertyName": "type",
        "mapping": {
            kind: f"#/components/schemas/{variant}"
            for kind, (variant, _) in item_bodies.items()
        },
    }
    assert {choice["$ref"] for choice in item["oneOf"]} == set(
        item["discriminator"]["mapping"].values()
    )
    for kind, (variant, body) in item_bodies.items():
        envelope = models[variant]
        assert {"_id", "item_id", "thread_id", "sequence", "type", "body"} <= set(
            envelope["required"]
        )
        assert envelope["properties"]["type"]["const"] == kind
        assert envelope["properties"]["body"] == {
            "$ref": f"#/components/schemas/{body}"
        }
        assert models[body]["type"] == "object"
        assert models[body]["properties"]
        assert models[body].get("additionalProperties") is not True
        assert "created_at" not in envelope["required"]
        assert envelope["properties"]["created_at"]["anyOf"] == [
            {"type": "string"},
            {"type": "null"},
        ]
    assert models["DraftView"]["properties"]["content"]["anyOf"] == [
        {"$ref": "#/components/schemas/AnnotationOutputView"},
        {"$ref": "#/components/schemas/ModellingOutputView"},
        {"$ref": "#/components/schemas/ExtractionOutputView"},
    ]
    assert set(models["TranscriptMessageView"]["properties"]) == {
        "role",
        "content",
        "tool_calls",
        "tool_call_id",
    }
    for field in [
        models["StageView"]["properties"]["transcript"],
        models["GenerationTurnView"]["properties"]["messages"],
    ]:
        assert field["items"] == {"$ref": "#/components/schemas/TranscriptMessageView"}
    assert models["CheckpointView"]["properties"]["stage"] == {
        "$ref": "#/components/schemas/StageView"
    }
    # Privacy applies to public thread responses. Auth/key request schemas
    # legitimately name credentials, so cannot share this field-name check.
    pending = ["PublicThreadView", "PublicThreadItemView"]
    visited = set()
    public_fields = set()
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        model = models[name]
        public_fields.update(model.get("properties", {}))
        for reference in re.findall(
            r'"\$ref": "#/components/schemas/([^"/]+)"', json.dumps(model)
        ):
            pending.append(reference)
    assert public_fields.isdisjoint(
        {"provider_state", "session_state", "api_key", "private_key", "access_token"}
    )
    paths = schema["paths"]
    assert "/auth/login" in paths
    assert "/api/corpus/documents" in paths
    assert models["CorePreviewEnabled"]["properties"]["enabled"]["const"] is True
    assert models["CorePreviewDisabled"]["properties"]["enabled"]["const"] is False
    preview_union = models["CorePreviewResponse"]
    assert "discriminator" not in preview_union
    settings = paths["/api/projects/{project_id}/settings"]
    for method in ("get", "put"):
        assert {
            (parameter["name"], parameter["in"])
            for parameter in settings[method]["parameters"]
        } == {("project_id", "path"), ("Authorization", "header")}
    assert settings["put"]["requestBody"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/SettingsMutation"
    }
    assert "/api/thread-batches/preview" in paths
    assert "/api/threads/{thread_id}/publication/prepare" in paths
    assert paths["/api/threads"]["get"]["responses"]["200"]["content"][
        "application/json"
    ]["schema"]["items"] == {
        "$ref": "#/components/schemas/PublicThreadView",
    }
    provenance = paths["/api/threads/{thread_id}/drafts/{draft_item_id}/provenance"][
        "get"
    ]
    revision = next(
        parameter
        for parameter in provenance["parameters"]
        if parameter["name"] == "revision"
    )
    assert revision["schema"]["minimum"] == 1
    assert revision["required"] is True
