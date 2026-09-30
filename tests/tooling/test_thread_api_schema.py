"""Schema generation shares route owners without booting configured services."""

import json
import os
import subprocess
import sys
from pathlib import Path


def test_thread_schema_is_isolated_and_preserves_concrete_wire_contracts():
    root = Path(__file__).resolve().parents[2]
    code = """
import json
import os
import sys
from scripts.generate_thread_api import thread_schema

def deny_effects(event, args):
    if event == "socket.connect":
        raise AssertionError("Schema generation attempted a connection")
    if event == "open" and str(args[0]).lower().endswith(".env"):
        raise AssertionError("Schema generation attempted to read credentials")

sys.addaudithook(deny_effects)
before = dict(os.environ)
schema = thread_schema()
assert dict(os.environ) == before
assert schema == thread_schema()
assert "datamodel_workflow.app" not in sys.modules
assert "datamodel_workflow.runtime_bootstrap" not in sys.modules
assert "PRIVATE_SCHEMA_SENTINEL" not in json.dumps(schema)
print(json.dumps(schema))
"""
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=root,
        env={**os.environ, "JWT_SECRET_KEY": "PRIVATE_SCHEMA_SENTINEL",
             "MONGO_URI": "mongodb://PRIVATE_SCHEMA_SENTINEL"},
        check=True, capture_output=True, text=True,
    )
    schema = json.loads(result.stdout)
    models = schema["components"]["schemas"]
    thread = models["PublicThreadView"]
    assert {"_id", "project_id", "owner_id", "lane", "current_attempt_id",
            "created_at", "updated_at", "revision"} <= set(thread["required"])
    assert thread["properties"]["created_at"]["type"] == "string"
    assert thread["properties"]["updated_at"]["type"] == "string"
    assert thread["properties"]["retry_at"]["anyOf"] == [{"type": "string"}, {"type": "null"}]
    assert "work" not in thread["properties"]
    assert models["ThreadEventsView"]["properties"]["items"]["items"] == {
        "$ref": "#/components/schemas/PublicThreadItemView",
    }
    assert models["PublicThreadItemView"]["properties"]["body"]["additionalProperties"] is True
    assert "created_at" not in models["PublicThreadItemView"]["required"]
    assert models["PublicThreadItemView"]["properties"]["created_at"]["anyOf"] == [
        {"type": "string"}, {"type": "null"},
    ]
    paths = schema["paths"]
    assert "/api/thread-batches/preview" in paths
    assert "/api/threads/{thread_id}/publication/prepare" in paths
    assert paths["/api/threads"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]["items"] == {
        "$ref": "#/components/schemas/PublicThreadView",
    }
    provenance = paths["/api/threads/{thread_id}/drafts/{draft_item_id}/provenance"]["get"]
    revision = next(parameter for parameter in provenance["parameters"] if parameter["name"] == "revision")
    assert revision["schema"]["minimum"] == 1
    assert revision["required"] is True
