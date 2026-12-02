"""RE-7: a paired installed connector runs Python tools as a tester's PC does.

`start`/`finish`: the library's Python ranking tool runs. `package-start`, `package-run` and
`package-finish`: a fictional project tool that pins `embedding==0.5.1`, which this test's
release does not carry (it is built `--without-git-wheels`, as 0.1.10 lacked it, #206): the
step names the package and its remedy, starts once the PC's owner names its reviewed wheel,
and shows the tool's own refusal once.

Runs in the disposable server container, never on the clean client. Only public HTTP
APIs are used; the SDK, interpreter and sandbox all belong to the installed connector.
"""

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from dmw.content.project.item_files import read_item_file
from dmw.seeding import DmwApiClient, UrllibTransport
from dmw.seeding.loader_change_sets import merge_loader_change_set
from dmw.seeding.project_curators import curate_seeded_kinds

ORIGIN = "http://127.0.0.1:8000"
STATE = Path("/tmp/packaged-tool-check.json")
PACKAGE_STATE = Path("/tmp/packaged-package-check.json")
REFUSAL = "The fictional ranking names no reviewed source."
api = DmwApiClient(UrllibTransport(ORIGIN))
user = api.log_in("ada.admin@example.invalid", "fictional-password-of-the-install-test")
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


def package_tool(item_id, name, requires_python):
    """A fictional tool that needs the reviewed first-party package, and refuses when asked to."""
    return f'''# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "{item_id}"
# name = "{name}"
# description = "Ranks one fictional reference once the reviewed embedding package is set up."
# runtime = "python"
# model_use = "none"
#
# [parameters.refuse]
# label = "Refuse"
# type = "integer"
# minimum = 0
# maximum = 1
# default = 0
# description = "1: the tool refuses in its own words."
#
# [outputs.ranking]
# label = "Ranking"
# kind = "item_refs"
# description = "One fictional reference."
#
# [limits]
# timeout_seconds = 120
# memory_megabytes = 512
# output_megabytes = 2
# ///
# /// script
# requires-python = "{requires_python}"
# dependencies = ["embedding==0.5.1"]
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

import embedding
from dmw_tool_sdk import read_request, write_result

request = read_request()
if request["parameters"]["refuse"] == 1:
    raise SystemExit("{REFUSAL}")
write_result({{"ranking": [{{"ref": "fictional:ada", "score": 1}}]}})
'''


def call(method, path, body=None):
    request = urllib.request.Request(
        ORIGIN + "/api" + path,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + token,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(
            f"{method} {path}: {error.code} {error.read().decode()}"
        ) from error


def new_thread(project, title, client_key, connector_id):
    content = api.project_content(project)
    thread = call(
        "POST",
        f"/projects/{project}/threads",
        {
            "title": title,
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
            "client_request_id": client_key,
        },
    )["thread_id"]
    call("POST", f"/threads/{thread}/attach", {"connector_id": connector_id})
    return thread


def run_step(thread, tool, client_key, parameters, input_values):
    call(
        "POST",
        f"/threads/{thread}/turns",
        {
            "kind": "step",
            "tool": tool,
            "client_request_id": client_key,
            "parameters": parameters,
            "input_values": input_values,
        },
    )


def finished_tool_turns(thread, count, seconds):
    """The thread's entries once it holds `count` finished tool turns."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        entries = call("GET", f"/threads/{thread}/entries")["entries"]
        finished = [
            e["payload"]
            for e in entries
            if e["payload"]["kind"] == "tool_turn_finished"
        ]
        if len(finished) >= count:
            print(json.dumps(finished[count - 1], indent=2), flush=True)
            return entries, finished[count - 1]
        time.sleep(1)
    raise RuntimeError(
        f"No tool result {count} within {seconds} s: " + json.dumps(entries)
    )


if sys.argv[1] == "start":
    api.wait_for_dmw_library()
    library = api.library_named("DMW library").id
    tool = api.item_reference(library, "01a159ea-48b7-716d-9e8f-6f6fca061c6c")
    assert tool, "The installed DMW library has no merge_rankings tool"
    project = call("POST", "/projects", {"name": "Packaged runtime fictional check"})[
        "id"
    ]
    thread = new_thread(
        project, "Fuse fictional rankings", "packaged-python-thread", sys.argv[2]
    )
    run_step(
        thread,
        tool,
        "packaged-python-run",
        {"k": 1, "depth": 10, "maximum_results": 10},
        {
            "first": [
                {"ref": "fictional:ada", "score": 8},
                {"ref": "fictional:bea", "score": 7},
            ],
            "second": [{"ref": "fictional:bea", "score": 99}],
        },
    )
    STATE.write_text(json.dumps({"thread": thread}))
    print(f"Requested library merge_rankings {tool} on installed connector", flush=True)
elif sys.argv[1] == "finish":
    thread = json.loads(STATE.read_text())["thread"]
    entries, result = finished_tool_turns(thread, 1, 240)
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
elif sys.argv[1] == "package-start":
    project = call("POST", "/projects", {"name": "Packaged setup fictional check"})[
        "id"
    ]
    curate_seeded_kinds(api, project, user, {"tool"})
    # The second asks for a Python no one offers: a uv step whose words name no known cause.
    items = [
        read_item_file(package_tool(item_id, name, python).encode())
        for item_id, name, python in (
            (
                "01a159ea-48b7-7c0d-9e8f-6f6fca061206",
                "fictional_package_check",
                "==3.12.*",
            ),
            (
                "01a159ea-48b7-7c0d-9e8f-6f6fca061207",
                "fictional_python_check",
                "==3.99.*",
            ),
        )
    ]
    edits = [
        {
            "operation": "create",
            "item_id": str(item.item_id),
            "content": item.content.model_dump(mode="json"),
        }
        for item in items
    ]
    proposed = api.propose_change_set(
        project, "Fictional tools needing their setup", edits
    )
    merge_loader_change_set(
        api, proposed.change_set.change_set_id, "The install test's fictional tools."
    )
    tools = {
        name: api.item_reference(project, str(item.item_id))
        for name, item in zip(("package", "python"), items, strict=True)
    }
    assert all(tools.values()), (
        "The fictional tools are not in the project after their merge"
    )
    thread = new_thread(
        project, "Check a reviewed package", "packaged-package-thread", sys.argv[2]
    )
    PACKAGE_STATE.write_text(json.dumps({"thread": thread, "tools": tools}))
    run_step(thread, tools["package"], "packaged-package-run-1", {"refuse": 0}, {})
    tool = tools["package"]
    print(
        f"Requested the fictional tool {tool}, which pins embedding==0.5.1", flush=True
    )
elif sys.argv[1] == "package-run":
    state = json.loads(PACKAGE_STATE.read_text())
    # package-run <run number> <package|python> <refuse 0|1>
    run_step(
        state["thread"],
        state["tools"][sys.argv[3]],
        f"packaged-package-run-{sys.argv[2]}",
        {"refuse": int(sys.argv[4])},
        {},
    )
elif sys.argv[1] == "package-finish":
    thread = json.loads(PACKAGE_STATE.read_text())["thread"]
    count, expected = int(sys.argv[2]), sys.argv[3]
    entries, result = finished_tool_turns(thread, count, 480)
    problem = result.get("problem") or {}
    if expected == "not_carried":
        # The Run names the package, its version and the remedy, never the internet (#206).
        assert result["outcome"] == "failed", (
            "The tool without its reviewed package did not fail"
        )
        assert problem.get("code") == "tool_environment_failed", problem
        assert (problem.get("details") or {}).get("reason") == "package_not_carried", (
            problem
        )
        assert "embedding 0.5.1" in problem.get("detail", ""), problem
        assert "find_links" in problem.get("detail", ""), problem
        print(
            "PASS the step names the missing reviewed package embedding 0.5.1 and its remedy"
        )
    elif expected == "no_python":
        # A uv step with no known cause names that step, not "the log says why" (#207, D-4).
        assert result["outcome"] == "failed", "The tool without its Python did not fail"
        assert problem.get("code") == "tool_environment_failed", problem
        assert problem.get("detail") == (
            "uv could not make the tool's Python environment on this PC."
        ), problem
        print("PASS a setup step uv gives no known cause for is named in DMW's words")
    elif expected == "completed":
        assert result["outcome"] == "completed", (
            "The step did not start after the repair"
        )
        print(
            "PASS after the repair the same step sets up its environment and completes"
        )
    else:
        assert result["outcome"] == "failed", "The refusing tool did not fail"
        assert problem.get("code") == "tool_failed", problem
        assert REFUSAL in problem.get("detail", ""), problem
        # Once in the whole Run, not repeated by another entry or the launcher's own exit.
        shown = json.dumps(entries).count(REFUSAL)
        assert shown == 1, f"The refusal appears {shown} times in the Run"
        print("PASS the tool's refusal reaches the Run once, in its own words")
