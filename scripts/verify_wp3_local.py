"""Read-only checks for the disposable local application and installed workflow.

The authenticated, generated-output journey lives in scripts.research_trial.
This helper only checks the local services, model catalogue, installed stage
catalogue, and Core preview; it never creates records or runs a provider.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from pymongo import MongoClient
from pymongo.database import Database
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.local_wp2 import API, UI, LOCAL_MONGO_DB, LOCAL_MONGO_URI, ROOT
from scripts.verify_wp2_local import request, require, verify_core_preview

LOGIN = ROOT / ".local" / "wp3" / "login.json"


def local_database() -> tuple[MongoClient[dict[str, Any]], Database[dict[str, Any]]]:
    """Return only the fixed disposable database for the corpus check helper."""
    require(
        LOCAL_MONGO_URI == "mongodb://127.0.0.1:27027"
        and LOCAL_MONGO_DB == "dmw_refactor_wp2",
        "WP3 helper requires the fixed WP2 localhost database.",
    )
    client: MongoClient[dict[str, Any]] = MongoClient(
        LOCAL_MONGO_URI, serverSelectionTimeoutMS=3000
    )
    client.admin.command("ping")
    return client, client[LOCAL_MONGO_DB]


def credentials() -> dict[str, str]:
    require(LOGIN.is_file(), f"Local reviewer credentials are missing: {LOGIN}.")
    value: dict[str, str] = json.loads(LOGIN.read_text(encoding="utf-8"))
    require(
        value.get("username") == "wp3-reviewer"
        and value.get("email") == "wp3-reviewer@example.com"
        and bool(value.get("password")),
        "The WP3 local credential file has an unexpected account.",
    )
    return value


def login(session: requests.Session) -> None:
    account = credentials()
    token = request(
        session,
        "POST",
        "/auth/login",
        json={
            "login": account["username"],
            "password": account["password"],
        },
    )
    session.headers["Authorization"] = "Bearer " + token["access_token"]
    user = request(session, "GET", "/auth/me")
    require(
        user.get("username") == "wp3-reviewer" and user.get("permission_level") == 1,
        "Expected the dedicated local editor account with permission level 1.",
    )


def verify_catalogue(session: requests.Session) -> None:
    for use_case in ("ontology", "ner"):
        catalog = request(
            session, "GET", "/api/models/catalog", params={"use_case": use_case}
        )
        entries = catalog.get("models", [])
        require(bool(entries), f"The {use_case} model catalogue is empty.")
        require(
            all(
                entry.get("provider")
                and entry.get("provider_model_id")
                and entry.get("input_name") == entry.get("provider_model_id")
                for entry in entries
            ),
            f"The {use_case} catalogue lost explicit pairs.",
        )
        require(
            len({(entry["provider"], entry["provider_model_id"]) for entry in entries})
            == len(entries),
            f"The {use_case} catalogue has duplicate provider/model pairs.",
        )
        require(
            bool(catalog.get("default_provider")),
            f"The {use_case} default provider is absent.",
        )


def verify_stage_catalogue(session: requests.Session) -> None:
    catalog = request(
        session, "GET", "/api/prompt-sets/stage-types", params={"task": "datamodel"}
    )
    items = catalog.get("items", [])
    require(bool(items), "The installed datamodel stage catalogue is empty.")
    require(
        any(item.get("type") == "model" for item in items),
        "The installed datamodel stage catalogue has no model stage.",
    )


def verify_frontend_routes(session: requests.Session) -> None:
    for route in (
        "/login",
        "/app?view=ontology&ontology_source=core",
        "/app?view=regest",
    ):
        page = session.get(
            UI + route,
            headers={"Accept": "text/html"},
            timeout=30,
            allow_redirects=False,
        )
        require(
            page.status_code == 200 and 'id="root"' in page.text,
            f"The existing frontend route {route} is unavailable on port 3012.",
        )


def verify(session: requests.Session) -> None:
    require(
        API == "http://127.0.0.1:8012" and UI == "http://127.0.0.1:3012",
        "WP3 verification requires the fixed disposable local application.",
    )
    verify_frontend_routes(session)
    login(session)
    verify_catalogue(session)
    verify_stage_catalogue(session)
    verify_core_preview(session)
    print("WP3 local catalogue, Core, stage, and frontend diagnostics passed.")
    print("For a generated-output journey, use scripts.research_trial.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", choices=("verify",), default="verify")
    parser.parse_args()
    try:
        with requests.Session() as session:
            session.trust_env = False
            verify(session)
        return 0
    except (
        RuntimeError,
        OSError,
        ValueError,
        KeyError,
        requests.RequestException,
    ) as error:
        print(f"WP3 local check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
