"""Offline request evidence inventory, including its conservative scan gaps."""

from __future__ import annotations

import json
import os
import subprocess
import sys

from pathlib import Path, PureWindowsPath

import pytest

from scripts import generate_thread_api as generator


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("D:/repo/src/routes.py", "src/routes.py"),
        (
            "C:/Users/runner/python/fastapi/applications.py",
            "<external:fastapi.applications>",
        ),
        (
            "D:/Users/runner/python/fastapi/applications.py",
            "<external:fastapi.applications>",
        ),
        ("D:/repo/../private/routes.py", "<external:fastapi.applications>"),
        (
            "D:/repo/.venv/Lib/site-packages/fastapi/applications.py",
            "<external:fastapi.applications>",
        ),
    ],
)
def test_owner_source_handles_windows_drives_without_external_paths(source, expected):
    assert (
        generator.owner_source(
            PureWindowsPath(source), PureWindowsPath("D:/repo"), "fastapi.applications"
        )
        == expected
    )


@pytest.mark.parametrize("system_name", ["SystemDrive", "SYSTEMDRIVE", "systemdrive"])
def test_isolated_environment_keeps_os_paths_without_credentials(system_name):
    environment = generator.isolated_environment(
        {
            system_name: "Z:",
            "SystemRoot": "Z:/Windows",
            "windir": "Z:/Windows",
            "Processor_Architecture": "AMD64",
            "JWT_SECRET_KEY": "private",
            "MONGO_URI": "mongodb://private",
            "DMW_STORE_CHECK_TOKEN": "private",
            "PYTHON_DOTENV_DISABLED": "0",
        }
    )
    assert environment == {
        system_name: "Z:",
        "SystemRoot": "Z:/Windows",
        "windir": "Z:/Windows",
        "Processor_Architecture": "AMD64",
        "PYTHON_DOTENV_DISABLED": "1",
    }


def test_inventory_failure_includes_child_stderr(monkeypatch):
    monkeypatch.setattr(
        generator.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            [], 1, "", "ValueError: different mounts"
        ),
    )
    with pytest.raises(RuntimeError, match="ValueError: different mounts"):
        generator.mounted_endpoints()


def write(root: Path, name: str, content: str) -> None:
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(content, encoding="utf-8")


def endpoint(method: str, path: str) -> dict[str, object]:
    return {
        "method": method,
        "path": path,
        "owner": {"file": "routes.py", "line": 1, "function": "handler"},
        "disposition": "retained",
    }


def test_inventory_locates_requests_and_keeps_schema_and_dynamic_gaps(tmp_path):
    write(
        tmp_path,
        "frontend/src/api.ts",
        """const base = "/api/runs";
// Don't treat api.delete("/api/comment") as a request.
export function createApi(api) {
  return {
    start: () => api.post<{ nested: { value: string; }; }>(`${base}`, {}),
    get: (id) => api.get<{ nested: { value: string; }; }>(`${base}/${encodeURIComponent(id)}`),
    capabilities: () => api.get(`${base}/capabilities`),
    edit: (id) => fetchJSON(apiUrl(`${base}/${id}`), {method: "PATCH"}),
    unknown: () => helper(`/api/github_${kind}/tags`),
  };
}
""",
    )
    write(tmp_path, "frontend/src/api.generated.ts", 'api.get("/api/schema-only")')
    write(
        tmp_path,
        "tests/test_api.py",
        """@app.get("/api/decorator")
def test_requests(client):
    url = "/api/runs/literal-run"
    client.get(url)
    client.post("/api/runs", json={})
    schema["paths"]["/api/schema-only"]
""",
    )
    write(
        tmp_path,
        "scripts/seed.py",
        """def seed(client):
    request(client, "POST", "/api/runs")
    client.request(method="GET", url="/api/runs/seeded")
""",
    )
    mounts = [
        endpoint("POST", "/api/runs"),
        endpoint("GET", "/api/runs/{run_id}"),
        endpoint("PATCH", "/api/runs/{run_id}"),
        endpoint("GET", "/api/runs/capabilities"),
        endpoint("GET", "/api/schema-only"),
        endpoint("GET", "/api/decorator"),
    ]
    result = generator.route_inventory(tmp_path, endpoints=mounts)
    routes = {(row["method"], row["path"]): row for row in result["routes"]}
    start = routes["POST", "/api/runs"]
    assert {ref["kind"] for ref in start["consumers"]} == {"frontend", "tool"}
    assert start["request_tests"][0]["function"] == "test_requests"
    assert start["gaps"] == []
    get = routes["GET", "/api/runs/{run_id}"]
    assert {ref["function"] for ref in get["consumers"]} == {"get", "seed"}
    assert get["request_tests"][0]["path"] == "/api/runs/literal-run"
    assert routes["PATCH", "/api/runs/{run_id}"]["consumers"][0]["function"] == "edit"
    assert (
        routes["GET", "/api/runs/capabilities"]["consumers"][0]["function"]
        == "capabilities"
    )
    schema = routes["GET", "/api/schema-only"]
    assert schema["consumers"] == schema["request_tests"] == []
    assert schema["schema_references"][0]["function"] == "test_requests"
    assert len(schema["gaps"]) == 2
    assert routes["GET", "/api/decorator"]["request_tests"] == []
    assert result["scan_gaps"] == [
        {
            "file": "frontend/src/api.ts",
            "line": 9,
            "function": "unknown",
            "kind": "frontend",
            "function_resolution": "nearest named declaration; lexical scope unverified",
            "method": "UNKNOWN",
            "path": "/api/github_{}/tags",
        }
    ]


def test_connect_url_helper_and_subclass_keep_actual_websocket_consumer(tmp_path):
    write(
        tmp_path,
        "connect/src/client.py",
        """def websocket_url(origin):
    return scheme + origin[index:] + "/api/runners/connect"
class NoRedirect(connect):
    pass
async def run(origin):
    async with NoRedirect(websocket_url(origin)) as socket:
        pass
""",
    )
    result = generator.route_inventory(
        tmp_path, endpoints=[endpoint("WEBSOCKET", "/api/runners/connect")]
    )
    route = result["routes"][0]
    assert route["consumers"][0]["function"] == "run"
    assert route["consumers"][0]["kind"] == "connect"
    assert len(route["gaps"]) == 1


def test_inventory_cli_prints_without_generating_types(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["generate_thread_api.py", "--inventory"])
    monkeypatch.setattr(generator, "route_inventory", lambda: {"routes": []})
    monkeypatch.setattr(
        generator.shutil,
        "which",
        lambda _: (_ for _ in ()).throw(AssertionError("npm")),
    )
    assert generator.main() == 0
    assert json.loads(capsys.readouterr().out) == {"routes": []}


def test_actual_mounts_are_isolated_and_include_websocket(monkeypatch):
    monkeypatch.setenv("INVENTORY_ENV_SENTINEL", "preserved")
    application_before = sys.modules.get("datamodel_workflow.app")
    routes = generator.mounted_endpoints()
    assert os.environ["INVENTORY_ENV_SENTINEL"] == "preserved"
    assert sys.modules.get("datamodel_workflow.app") is application_before
    keyed = {(row["method"], row["path"]): row for row in routes}
    assert ("POST", "/api/runs") in keyed
    assert ("POST", "/auth/login") in keyed
    socket = keyed["WEBSOCKET", "/api/runners/connect"]
    assert socket["owner"]["file"] == "src/datamodel_workflow/routes/runners.py"
    assert socket["owner"]["line"] > 0
    assert socket["disposition"] == "retained"
    assert keyed["GET", "/openapi.json"]["disposition"] == "infrastructure"
    assert (
        keyed["GET", "/openapi.json"]["owner"]["file"]
        == "<external:fastapi.applications>"
    )


def test_inventory_excludes_abandoned_frontend_even_when_it_exists(tmp_path):
    write(tmp_path, "frontend/src/api.ts", 'api.get("/api/retained")')
    write(tmp_path, "frontend-next/src/api.ts", 'api.get("/api/abandoned")')
    result = generator.route_inventory(
        tmp_path,
        endpoints=[endpoint("GET", "/api/retained"), endpoint("GET", "/api/abandoned")],
    )
    retained, abandoned = result["routes"]
    assert retained["consumers"][0]["file"] == "frontend/src/api.ts"
    assert abandoned["consumers"] == []
    assert len(abandoned["gaps"]) == 2
    assert result["scan_gaps"] == []


@pytest.mark.parametrize("mode", ["generate", "check", "drift", "missing"])
def test_generator_only_writes_and_checks_retained_frontend(
    monkeypatch, tmp_path, mode
):
    content = "// fictional generated contract\n"
    output = tmp_path / "frontend/src/threads/api.generated.ts"
    abandoned = tmp_path / "frontend-next/src/api/schema.generated.ts"
    write(
        tmp_path,
        str(abandoned.relative_to(tmp_path)),
        "// abandoned, deliberately stale\n",
    )
    if mode != "missing":
        write(
            tmp_path,
            str(output.relative_to(tmp_path)),
            content if mode == "check" else "// stale\n",
        )
    monkeypatch.setattr(generator, "ROOT", tmp_path)
    monkeypatch.setattr(generator, "OUTPUT", output)
    monkeypatch.setattr(generator, "application_schema", lambda: {"paths": {}})
    monkeypatch.setattr(generator.shutil, "which", lambda _name: "fixture-npm")
    arguments = ["generate_thread_api.py"] + ([] if mode == "generate" else ["--check"])
    monkeypatch.setattr(sys, "argv", arguments)

    def generate(command, *, cwd, check):
        assert cwd == tmp_path / "frontend"
        assert check is True
        Path(command[command.index("--output") + 1]).write_text(
            content, encoding="utf-8"
        )
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(generator.subprocess, "run", generate)
    assert generator.main() == (1 if mode in {"drift", "missing"} else 0)
    assert abandoned.read_text(encoding="utf-8") == "// abandoned, deliberately stale\n"
    if mode in {"generate", "check"}:
        assert output.read_text(encoding="utf-8") == content
    elif mode == "drift":
        assert output.read_text(encoding="utf-8") == "// stale\n"
    else:
        assert not output.exists()
