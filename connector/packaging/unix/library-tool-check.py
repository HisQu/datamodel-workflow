"""RE-7: a paired installed connector runs the library's Python ranking tool.

Runs in the disposable server container, never on the clean client. Only public HTTP
APIs are used; the SDK, interpreter and sandbox all belong to the installed connector.
"""

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dmw.seeding import DmwApiClient, UrllibTransport

ORIGIN = "http://127.0.0.1:8000"
STATE = Path("/tmp/packaged-tool-check.json")
api = DmwApiClient(UrllibTransport(ORIGIN))
api.log_in("ada.admin@example.invalid", "fictional-password-of-the-install-test")
session = urllib.request.Request(
    ORIGIN + "/api/accounts/sessions",
    data=json.dumps(
        {
            "email": "ada.admin@example.invalid",
            "password": "fictional-password-of-the-install-test",
            "transport": "bearer",
        }
    ).encode(),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(session, timeout=30) as response:
    token = json.load(response)["session_token"]


def call(method, path, body=None):
    request = urllib.request.Request(
        ORIGIN + "/api" + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + token},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{method} {path}: {error.code} {error.read().decode()}") from error


if sys.argv[1] == "start":
    api.wait_for_dmw_library()
    library = api.library_named("DMW library").id
    tool = api.item_reference(library, "01a159ea-48b7-716d-9e8f-6f6fca061c6c")
    assert tool, "The installed DMW library has no merge_rankings tool"
    project = call("POST", "/projects", {"name": "Packaged runtime fictional check"})["id"]
    content = api.project_content(project)
    thread = call(
        "POST",
        f"/projects/{project}/threads",
        {
            "title": "Fuse fictional rankings",
            "workflow": None,
            "bindings": {
                "content_version": str(content.latest_version),
                "corpus_version": None,
                "subject": None,
            },
            "settings": {
                "route": None,
                "step_routes": {},
                "permission_profile": "dmw_tools_only",
                "reply_tools": {"dmw": [], "skill_servers": [], "agent_skills": []},
                "reply_item_kinds": [],
                "agent_instructions": None,
                "history_preamble": "full_history@1",
            },
            "client_request_id": "packaged-python-thread",
        },
    )["thread_id"]
    call("POST", f"/threads/{thread}/attach", {"connector_id": sys.argv[2]})
    call(
        "POST",
        f"/threads/{thread}/turns",
        {
            "kind": "step",
            "tool": tool,
            "client_request_id": "packaged-python-run",
            "parameters": {"k": 1, "depth": 10, "maximum_results": 10},
            "input_values": {
                "first": [
                    {"ref": "fictional:ada", "score": 8},
                    {"ref": "fictional:bea", "score": 7},
                ],
                "second": [{"ref": "fictional:bea", "score": 99}],
            },
        },
    )
    STATE.write_text(json.dumps({"thread": thread}))
    print(f"Requested library merge_rankings {tool} on installed connector", flush=True)
else:
    thread = json.loads(STATE.read_text())["thread"]
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        entries = call("GET", f"/threads/{thread}/entries")["entries"]
        finished = [e["payload"] for e in entries if e["payload"]["kind"] == "tool_turn_finished"]
        if finished:
            result = finished[-1]
            print(json.dumps(result, indent=2), flush=True)
            assert result["outcome"] == "completed", (
                "The installed connector did not complete the Python tool"
            )
            assert result["reported_by"] == "connector"
            assert result["runtime"]["runtime"] == "python"
            assert result["runtime"]["environment_digest"].startswith("sha256:")
            outputs = [e["payload"] for e in entries if e["payload"]["kind"] == "step_output"]
            print(json.dumps(outputs, indent=2), flush=True)
            # Hand calculation: Bea = 1/3 + 1/2, Ada = 1/2 (k=1).
            ranking = outputs[-1]["output"]["value"]
            assert [row["ref"] for row in ranking] == ["fictional:bea", "fictional:ada"]
            assert abs(ranking[0]["score"] - 5 / 6) < 1e-12
            assert ranking[1]["score"] == 0.5
            print(
                "PASS installed library Python tool: managed Python, sandbox, SDK and expected ranking"
            )
            break
        if sys.argv[1] == "probe":
            break
        time.sleep(1)
    else:
        raise RuntimeError(
            "No installed-connector tool result within 240 s: " + json.dumps(entries)
        )
