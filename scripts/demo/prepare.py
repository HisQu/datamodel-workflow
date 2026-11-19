"""One-time, fictional demo preparation. No model calls or database edits.

Run individual stages once and inspect their receipts before continuing. Seeding
uses DMW's native seeder; recording export is native; other writes use its public API.
"""

import argparse
import json
import os
import subprocess
import time
from contextlib import closing
from pathlib import Path

import httpx2

ROOT = Path(__file__).resolve().parents[2]
DEMO = Path(os.environ.get("DMW_DEMO_ROOT", "C:/Users/Johannes/Documents/DMW/.local/demo/ready"))
PASSWORD = "correct horse battery staple"
CORA = "cora.curator@example.invalid"


def api():
    client = httpx2.Client(base_url="http://localhost:5173/api", timeout=600)
    response = client.post(
        "/accounts/sessions",
        json={
            "email": CORA,
            "password": PASSWORD,
            "transport": "bearer",
        },
    )
    response.raise_for_status()
    client.headers["Authorization"] = "Bearer " + response.json()["session_token"]
    return client


def request(client, method, path, body=None):
    response = client.request(method, path, json=body)
    response.raise_for_status()
    return response.json() if response.content else None


def fetched(client, project, source_id):
    """Ask for the upstream's fetch (answered at once) and wait, at most a minute, until
    the server's mirror loop has run it."""
    request(client, "POST", f"/sources/{source_id}/mirror/fetch")
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        sources = request(client, "GET", f"/projects/{project}/sources")
        fetch = next(s["fetch"] for s in sources if s["repository_id"] == source_id)
        if not fetch["fetching"]:
            if fetch["failure"] is not None:
                raise SystemExit(f"The demo upstream's fetch failed: {fetch['failure']}")
            return
        time.sleep(0.5)
    raise SystemExit("The demo upstream was not fetched within a minute.")


def receipt(name, value):
    (DEMO / (name + ".json")).write_text(json.dumps(value, indent=2), encoding="utf-8")


def accounts():
    with httpx2.Client(base_url="http://localhost:5173/api") as client:
        if request(client, "GET", "/accounts/first-administrator")["setup_open"]:
            request(
                client,
                "POST",
                "/accounts/first-administrator",
                {
                    "email": CORA,
                    "password": PASSWORD,
                    "display_name": "Cora Curator",
                    "setup_token": "fictional-demo-ready-setup-token-20261026",
                },
            )
    with closing(api()) as client:
        if not any(
            user["email"] == "hanna.historian@example.invalid"
            for user in request(client, "GET", "/accounts/users")
        ):
            request(
                client,
                "POST",
                "/accounts/registrations",
                {
                    "email": "hanna.historian@example.invalid",
                    "password": PASSWORD,
                    "display_name": "Hanna Historian",
                    "locale": "en",
                },
            )
        users = request(client, "GET", "/accounts/users")
        hanna = next(user for user in users if user["email"] == "hanna.historian@example.invalid")
        if hanna["state"] != "active":
            request(client, "POST", f"/accounts/users/{hanna['id']}/approve")
        receipt("accounts", {user["display_name"]: user["id"] for user in users})


def seed():
    environment = dict(
        os.environ,
        UV_NO_SYNC="1",
        LOCAL_ORIGIN="http://localhost:5173",
        RG_DATA_DIRECTORY=str(DEMO / "RG_data"),
    )
    # just's preparation output is copied into the instance after it completes.
    subprocess.run(
        ["just", "seed-rg", CORA, "RG", "--password-stdin"],
        cwd=ROOT,
        env=environment,
        input=PASSWORD + "\n",
        text=True,
        check=True,
    )
    # The project that develops DMW's own ontologies (J-15 a), shown and checked in DMW.
    subprocess.run(
        ["just", "seed-dmw-process-ontology", CORA, "--password-stdin"],
        cwd=ROOT,
        env=environment,
        input=PASSWORD + "\n",
        text=True,
        check=True,
    )


def export_recordings():
    from dmw.kernel.json_forms import readable_json_bytes
    from dmw.seeding.api_client import DmwApiClient
    from dmw.seeding.saved_runs import export_saved_run
    from dmw.seeding.urllib_transport import UrllibTransport

    native = DmwApiClient(UrllibTransport("http://localhost:5173", 600))
    native.log_in(CORA, PASSWORD)
    ids = json.loads((DEMO / "ids.json").read_text())
    folder = DEMO / "recordings"
    folder.mkdir(exist_ok=True)
    for kind in ("changed", "unchanged"):
        run = export_saved_run(native, ids[kind + "_thread"])
        (folder / (kind + "-at-a.json")).write_bytes(
            readable_json_bytes(run.model_dump(mode="json"))
        )
        print(f"Exported {kind}: {len(run.thread['entries'])} entries; {run.provenance.model}")


def source(policy="automatic"):
    """Connect the RG source; `policy` says how the connection updates the corpus."""
    ids = json.loads((DEMO / "ids.json").read_text())
    project = ids["project"]
    with closing(api()) as client:
        members = request(client, "GET", f"/projects/{project}/members")
        if not any(m["user"]["email"] == "hanna.historian@example.invalid" for m in members):
            # As the settings page does: find the account by its whole email, add it by ID.
            [hanna] = request(
                client,
                "POST",
                f"/projects/{project}/member-suggestions",
                {"query": "hanna.historian@example.invalid"},
            )
            request(
                client,
                "POST",
                f"/projects/{project}/members",
                {"user_id": hanna["user_id"], "role": "contributor"},
            )
        workspace = request(client, "GET", f"/projects/{project}/workspace")
        sources = request(client, "GET", f"/projects/{project}/sources")
        source = next((s for s in sources if s["name"] == "RG demo"), None)
        if source is None:
            source = request(client, "POST", f"/projects/{project}/sources", {"name": "RG demo"})
            request(
                client,
                "PUT",
                f"/sources/{source['repository_id']}/mirror",
                {
                    "remote": str(DEMO / "RG_data"),
                    "branches": ["main"],
                    "interval_seconds": None,
                },
            )
            fetched(client, project, source["repository_id"])
        source_id = source["repository_id"]
        workspace_id = workspace["repository"]["repository_id"]
        if not workspace["mounts"]:
            request(
                client,
                "POST",
                f"/workspaces/{workspace_id}/mounts",
                {
                    "source_id": source_id,
                    "name": "rg",
                    "policy": "automatic",
                    "selection": ["rg_json"],
                },
            )
        workflows = request(client, "GET", f"/projects/{project}/content/workflows")
        workflow = next(w for w in workflows["workflows"] if w["name"] == "Update the source")
        connections = request(client, "GET", f"/sources/{source_id}/connections")
        connection = (
            connections[0]
            if connections
            else request(
                client,
                "POST",
                f"/sources/{source_id}/connections",
                {
                    "corpus_id": ids["corpus"],
                    "workflow": workflow["reference"],
                    "policy": policy,
                },
            )
        )
        ids.update(source=source_id, workspace=workspace_id, connection=connection["connection_id"])
        receipt("ids", ids)
        receipt("source-prepared", connection)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["accounts", "seed", "export_recordings", "source"])
    parser.add_argument(
        "--policy",
        choices=["automatic", "on_demand"],
        default="automatic",
        help="source stage: how the connection updates the corpus",
    )
    options = parser.parse_args()
    if options.stage == "source":
        source(options.policy)
    else:
        globals()[options.stage]()
