"""Prepare and verify WP3 against the existing isolated WP2 localhost instance.

Setup writes only to its fixed local Mongo database. Verification uses test mode
only on a dedicated copied regest; it never invokes a real provider or GitHub write.
"""

from __future__ import annotations

import argparse
import json
import secrets
import sys
import time

from pymongo import MongoClient
import requests

try:
    from .local_wp2 import API, UI, LOCAL_MONGO_DB, LOCAL_MONGO_URI, ROOT
    from .verify_wp2_local import request, require, verify_core_preview
except ImportError:
    from local_wp2 import API, UI, LOCAL_MONGO_DB, LOCAL_MONGO_URI, ROOT
    from verify_wp2_local import request, require, verify_core_preview

sys.path.insert(0, str(ROOT / "src"))
from datamodel_workflow.generation_placeholders import (  # noqa: E402
    GENERATION_PLACEHOLDER_TYPE, GENERATION_PLACEHOLDER_VALUE,
)


RUNTIME = ROOT / ".local" / "wp3"
LOGIN = RUNTIME / "login.json"
SOURCE_REGEST_ID = "10100002"
TEST_REGEST_ID = "99990001"
TEST_VERSION = "9.9.9001"
E2E_TEST_VERSION = "9.9.9002"
REJECTED_VERSION = "9.9.9099"


def local_database():
    require(
        API == "http://127.0.0.1:8012"
        and UI == "http://127.0.0.1:3012"
        and LOCAL_MONGO_URI == "mongodb://127.0.0.1:27027"
        and LOCAL_MONGO_DB == "dmw_refactor_wp2",
        "WP3 setup requires the fixed WP2 localhost instance.",
    )
    client = MongoClient(LOCAL_MONGO_URI, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    return client, client[LOCAL_MONGO_DB]


def credentials() -> dict[str, str]:
    require(LOGIN.is_file(), f"Local reviewer credentials are missing: {LOGIN}.")
    value = json.loads(LOGIN.read_text(encoding="utf-8"))
    require(
        value.get("username") == "wp3-reviewer"
        and value.get("email") == "wp3-reviewer@example.com"
        and bool(value.get("password")),
        "The WP3 local credential file has an unexpected account.",
    )
    return value


def setup(session: requests.Session) -> None:
    """Idempotently create the isolated editor and one clearly copied local raw record."""
    RUNTIME.mkdir(parents=True, exist_ok=True)
    if not LOGIN.exists():
        with LOGIN.open("x", encoding="utf-8") as stream:
            json.dump({
                "username": "wp3-reviewer", "email": "wp3-reviewer@example.com",
                "password": secrets.token_urlsafe(24),
            }, stream, indent=2)
    account = credentials()
    client, database = local_database()
    try:
        registration = session.post(
            API + "/auth/register", json=account, timeout=30, allow_redirects=False,
        )
        require(registration.status_code in (200, 409),
                f"Local reviewer registration returned HTTP {registration.status_code}.")
        request(session, "POST", "/auth/login", json={
            "login": account["username"], "password": account["password"],
        })
        user = database["users"].find_one({"username_lc": "wp3-reviewer"})
        require(
            bool(user) and user.get("email_lc") == "wp3-reviewer@example.com",
            "The local reviewer name belongs to a different account.",
        )
        if user.get("permission_level") != 1:
            database["users"].update_one(
                {"_id": user["_id"], "username_lc": "wp3-reviewer"},
                {"$set": {"permission_level": 1}},
            )
        raw = database["RG_raw"]
        existing = raw.find_one({"id": TEST_REGEST_ID})
        if existing is None:
            source = raw.find_one({"id": SOURCE_REGEST_ID})
            require(bool(source), "The local WP2 raw sample 10100002 is unavailable.")
            copied = dict(source)
            copied.pop("_id", None)
            copied["id"] = TEST_REGEST_ID
            copied["wp3_local_provenance"] = {
                "source_regest_id": SOURCE_REGEST_ID,
                "purpose": "WP3 local test mode acceptance",
            }
            raw.insert_one(copied)
        else:
            require(
                existing.get("wp3_local_provenance", {}).get("source_regest_id")
                == SOURCE_REGEST_ID,
                "Dedicated WP3 regest ID is occupied by a different local record.",
            )
    finally:
        client.close()
    print(f"Local WP3 reviewer and copied regest {TEST_REGEST_ID} are ready.")


def login(session: requests.Session) -> dict:
    account = credentials()
    token = request(session, "POST", "/auth/login", json={
        "login": account["username"], "password": account["password"],
    })
    session.headers["Authorization"] = "Bearer " + token["access_token"]
    user = request(session, "GET", "/auth/me")
    require(user.get("username") == "wp3-reviewer" and user.get("permission_level") == 1,
            "Expected the dedicated local editor account with permission level 1.")
    return user


def verify_catalogue(session: requests.Session) -> None:
    for use_case in ("ontology", "ner"):
        catalog = request(session, "GET", "/api/models/catalog", params={"use_case": use_case})
        entries = catalog.get("models", [])
        require(bool(entries), f"The {use_case} model catalogue is empty.")
        require(all(entry.get("provider") and entry.get("provider_model_id")
                    and entry.get("input_name") == entry.get("provider_model_id")
                    for entry in entries), f"The {use_case} catalogue lost explicit pairs.")
        require(all(entry.get("display_name") == entry["provider_model_id"].removeprefix("models/")
                    for entry in entries if entry["provider"] == "google"),
                f"The {use_case} Google display labels still contain a resource prefix.")
        require(len({(entry["provider"], entry["provider_model_id"]) for entry in entries})
                == len(entries), f"The {use_case} catalogue has duplicate provider/model pairs.")
        require(any(entry["provider"] == "test" and entry["provider_model_id"] == "test"
                    for entry in entries), f"The {use_case} test mode is unavailable.")
        require(catalog.get("default_provider"), f"The {use_case} default provider is absent.")


def verify_missing_provider(session: requests.Session) -> None:
    response = request(session, "POST", "/api/ner/generate", expected=422, json={
        "model": "ambiguous-local-id", "guideline_version": REJECTED_VERSION,
        "regest_ids": [TEST_REGEST_ID], "branch": "main",
    })
    require(bool(response.get("detail")), "Missing-provider rejection had no detail.")
    client, database = local_database()
    try:
        require(
            database["annotations__main"].find_one({
                "regest_id": TEST_REGEST_ID, "version": REJECTED_VERSION,
            }) is None,
            "Rejected generation created an annotation placeholder.",
        )
    finally:
        client.close()


def stale_test_draft_filter(raw: dict | None, annotation: dict | None) -> dict | None:
    """Only our copied regest's exact empty synthetic draft may be regenerated."""
    if not raw or not annotation:
        return None
    if (raw.get("id") != TEST_REGEST_ID
            or raw.get("wp3_local_provenance", {}).get("source_regest_id") != SOURCE_REGEST_ID
            or annotation.get("regest_id") != TEST_REGEST_ID
            or annotation.get("version") != TEST_VERSION
            or annotation.get("type") != GENERATION_PLACEHOLDER_TYPE
            or annotation.get("value") != GENERATION_PLACEHOLDER_VALUE
            or annotation.get("header_entities") != []
            or annotation.get("subentry_entities") != []):
        return None
    return {
        "_id": annotation["_id"], "regest_id": TEST_REGEST_ID,
        "version": TEST_VERSION, "type": GENERATION_PLACEHOLDER_TYPE,
        "value": GENERATION_PLACEHOLDER_VALUE,
        "header_entities": [], "subentry_entities": [],
    }


def verify_test_generation(session: requests.Session) -> None:
    client, database = local_database()
    try:
        raw = database["RG_raw"].find_one({"id": TEST_REGEST_ID})
        require(bool(raw) and raw.get("wp3_local_provenance", {}).get("source_regest_id")
                == SOURCE_REGEST_ID, "Dedicated WP3 raw regest lost its source provenance.")
        prior = database["annotations__main"].find_one({
            "regest_id": TEST_REGEST_ID, "version": TEST_VERSION,
        })
        if prior and prior.get("type") == GENERATION_PLACEHOLDER_TYPE:
            stale_filter = stale_test_draft_filter(raw, prior)
            if stale_filter:
                linked = database["ontologies__main"].find_one({
                    "annotations": {"$elemMatch": {
                        "annotations_collection_id": str(prior["_id"]),
                    }},
                })
                require(linked is None, "Stale WP3 draft has a linked ontology; refusing reset.")
                deleted = database["annotations__main"].delete_one(stale_filter)
                require(deleted.deleted_count == 1, "Stale WP3 draft changed during reset.")
                prior = None
    finally:
        client.close()
    if prior is None:
        started = request(session, "POST", "/api/ner/generate", json={
            "model": "test", "provider": "test", "guideline_version": TEST_VERSION,
            "regest_ids": [TEST_REGEST_ID], "branch": "main",
        })
        session_id = started.get("session_id")
        require(bool(session_id), "Test mode returned no progress session.")
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            progress = request(session, "GET", f"/api/ner/progress/{session_id}")
            if progress.get("result") is not None:
                require(progress["result"].get("success") is True,
                        "Test mode generation failed; inspect backend logs.")
                break
            time.sleep(1)
        else:
            raise RuntimeError("Test mode generation did not finish within 60 seconds.")
    review = request(session, "POST", "/api/ner/review", json={
        "regest_id": TEST_REGEST_ID, "version": TEST_VERSION, "branch": "main",
    })
    draft = review.get("data", {})
    require(review.get("success") and draft.get("has_entities"),
            "Synthetic draft has no reviewable source-matched entities.")
    if draft.get("generation_placeholder"):
        header_entities = [dict(entity) for entity in draft.get("header_entities", [])]
        subentry_entities = [dict(entity) for entity in draft.get("subentry_entities", [])]
        edited = header_entities if header_entities else subentry_entities
        edited[0]["type"] = "Ort"
        accepted = request(session, "POST", "/api/ner/accept", json={
            "regest_id": TEST_REGEST_ID, "version": TEST_VERSION, "branch": "main",
            "header_entities": header_entities, "subentry_entities": subentry_entities,
        })
        require(accepted.get("success") is True, "Synthetic annotation accept failed.")
        review = request(session, "POST", "/api/ner/review", json={
            "regest_id": TEST_REGEST_ID, "version": TEST_VERSION, "branch": "main",
        })
        draft = review.get("data", {})
    entities = draft.get("header_entities", []) + draft.get("subentry_entities", [])
    require(review.get("success") and draft.get("has_entities")
            and not draft.get("generation_placeholder")
            and any(entity.get("type") == "Ort" for entity in entities),
            "Accepted synthetic annotation edit did not persist.")


def verify_e2e_test_mode(session: requests.Session) -> None:
    client, database = local_database()
    try:
        existing = database["ontologies__main"].find_one({
            "regest_id": TEST_REGEST_ID, "version": E2E_TEST_VERSION,
        })
    finally:
        client.close()
    if existing is None:
        tags = request(session, "GET", "/api/github_ontology/tags", params={"branch": "main"})
        available = tags.get("tags") or []
        require(bool(available), "No local-app ontology tag is available for test mode.")
        source_version = str(available[0]["name"]).removeprefix("v")
        result = request(session, "POST", "/api/workflow/e2e/run", json={
            "regest_id": TEST_REGEST_ID, "branch": "main",
            "annotation": {
                "model": "test", "provider": "test",
                "guideline_version": E2E_TEST_VERSION,
            },
            "ontology": {
                "version": E2E_TEST_VERSION,
                "ontology_version": source_version,
                "user_input": "Local test mode ontology review",
                "model_name": "test", "provider": "test",
                "include_annotations": True,
            },
            "persist_debug_output": False,
            "existing_data_policy": "reuse",
        })
        require(result.get("success") is True, "E2E test mode did not complete.")
    client, database = local_database()
    try:
        annotation = database["annotations__main"].find_one({
            "regest_id": TEST_REGEST_ID, "version": E2E_TEST_VERSION,
        })
        ontology = database["ontologies__main"].find_one({
            "regest_id": TEST_REGEST_ID, "version": E2E_TEST_VERSION,
        })
        require(bool(annotation and ontology), "E2E test mode did not persist both local results.")
        require(bool(ontology.get("tbox") and ontology.get("abox")),
                "E2E mock ontology is empty.")
    finally:
        client.close()


def verify_frontend_routes(session: requests.Session) -> None:
    for route in ("/login", "/app?view=ontology&ontology_source=core", "/app?view=regest"):
        page = session.get(
            UI + route, headers={"Accept": "text/html"}, timeout=30,
            allow_redirects=False,
        )
        require(page.status_code == 200 and 'id="root"' in page.text,
                f"The existing frontend route {route} is unavailable on port 3012.")


def verify(session: requests.Session) -> None:
    verify_frontend_routes(session)
    login(session)
    verify_catalogue(session)
    verify_core_preview(session)
    request(session, "GET", "/api/regest/10100002", params={
        "branch": "main", "regest_type": "raw",
    })
    verify_missing_provider(session)
    verify_test_generation(session)
    verify_e2e_test_mode(session)
    print("WP3 local API, Core regression and test mode review checks passed.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("setup", "verify"))
    args = parser.parse_args()
    try:
        with requests.Session() as session:
            session.trust_env = False
            if args.command == "setup":
                setup(session)
            else:
                verify(session)
        return 0
    except (RuntimeError, OSError, ValueError, KeyError, requests.RequestException) as error:
        print(f"WP3 local check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
