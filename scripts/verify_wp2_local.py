"""Verify the isolated local API without publication or generation."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, UTC
import secrets
import sys
from pathlib import Path
from typing import Any

import requests
import yaml
from rdflib import Graph

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.local_wp2 import API, RUNTIME, UI


LOGIN = RUNTIME / "login.json"
REPORT = RUNTIME / "verification.json"
SOURCE_ROUTE = "/api/github_ontology/files/by-ref"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def request(
    session: requests.Session,
    method: str,
    path: str,
    expected: int = 200,
    **kwargs: Any,
) -> dict[str, Any]:
    response = session.request(
        method, API + path, timeout=90, allow_redirects=False, **kwargs
    )
    require(
        response.status_code == expected,
        f"{method} {path}: expected HTTP {expected}, got {response.status_code}. See backend logs.",
    )
    payload: dict[str, Any] = response.json()
    return payload


def login(session: requests.Session) -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    if not LOGIN.exists():
        with LOGIN.open("x", encoding="utf-8") as stream:
            json.dump(
                {
                    "username": "wp2-reader",
                    "email": "wp2-reader@example.com",
                    "password": secrets.token_urlsafe(24),
                },
                stream,
                indent=2,
            )
    credentials = json.loads(LOGIN.read_text(encoding="utf-8"))
    # Register is idempotent for this disposable local account. Never reset an
    # existing password or elevate its permission to make a failed check pass.
    response = session.post(
        API + "/auth/register", json=credentials, timeout=30, allow_redirects=False
    )
    require(
        response.status_code in (200, 409),
        f"Local registration returned HTTP {response.status_code}; see backend logs.",
    )
    token = request(
        session,
        "POST",
        "/auth/login",
        json={"login": credentials["username"], "password": credentials["password"]},
    )
    session.headers["Authorization"] = "Bearer " + token["access_token"]


def source_hashes(payload: dict[str, Any]) -> dict[str, str]:
    """A successful partial response is insufficient: both exact files must exist."""
    hashes = {}
    for name, path in (
        ("ttl_raw", "files/raw/rg_ontology.ttl"),
        ("ttl_processed", "files/processed/rg_ontology.ttl"),
    ):
        file = payload.get("files", {}).get(name)
        require(
            isinstance(file, dict) and bool(file.get("content")),
            f"Missing or empty {name}; success:true does not establish file availability.",
        )
        require(file["path"] == path, f"Unexpected source path for {name}.")
        digest = hashlib.sha256(file["content"].encode("utf-8")).hexdigest()
        require(file["ttl_sha256"] == digest, f"Exact UTF-8 hash mismatch for {name}.")
        hashes[name] = digest
    require(
        (payload.get("ontology_ref") or {}).get("ttl_sha256")
        == hashes["ttl_processed"],
        "Ontology identity differs from the returned processed file.",
    )
    return hashes


def read_source(
    session: requests.Session, ref_type: str, ref_name: str
) -> dict[str, str]:
    payload = request(
        session,
        "GET",
        SOURCE_ROUTE,
        params={"project_id": "rg", "ref_type": ref_type, "ref_name": ref_name},
    )
    require(
        payload.get("ref_type") == ref_type and payload.get("ref_name") == ref_name,
        "The response identifies a different source selection.",
    )
    return source_hashes(payload)


def verify_core_preview(session: requests.Session) -> dict[str, Any]:
    profile = yaml.safe_load((RUNTIME / "project.yaml").read_text(encoding="utf-8"))
    if not profile.get("snapshot_catalog"):
        return {"enabled": False}
    payload = request(session, "GET", "/api/datamodel/core-preview")
    require(
        payload.get("enabled") is True, "Configured snapshot viewer is unavailable."
    )
    snapshot = request(session, "GET", "/api/datamodel/snapshots/current")
    require(
        payload["closure_sha256"] == snapshot["closure_sha256"],
        "Viewer and current snapshot have different closure identities.",
    )
    expected = {
        item["module_id"]: item["tbox"] for item in snapshot["manifest"]["modules"]
    }
    modules = {item["id"]: item for item in payload["modules"]}
    require(
        set(modules) == set(expected), "Viewer module inventory differs from snapshot."
    )
    for module_id, source in expected.items():
        shown = modules[module_id]
        require(
            (
                shown["repository"],
                shown["path"],
                shown["commit_sha"],
                shown["ttl_sha256"],
            )
            == (
                source["repository"],
                source["path"],
                source["commit_sha"],
                source["sha256"],
            ),
            f"Viewer source pin differs: {module_id}.",
        )
        require(shown["read_only"] is True, f"Viewer module is editable: {module_id}.")
    selected_id = "rgo_core" if "rgo_core" in modules else next(iter(modules))
    selected = request(
        session,
        "GET",
        "/api/datamodel/core-preview",
        params={
            "module_id": selected_id,
            "closure_sha256": payload["closure_sha256"],
        },
    )
    require(
        selected["closure_sha256"] == payload["closure_sha256"],
        "Module switch changed the selected closure.",
    )
    raw = selected["selected"]["raw_ttl"]
    require(
        hashlib.sha256(raw.encode("utf-8")).hexdigest()
        == modules[selected_id]["ttl_sha256"],
        "Viewer module bytes differ from snapshot.",
    )
    graph = Graph().parse(data=payload["selected"]["raw_ttl"], format="turtle")
    request(
        session,
        "GET",
        "/api/datamodel/core-preview",
        expected=403,
        params={"project_id": "other"},
    )
    with requests.Session() as anonymous:
        anonymous.trust_env = False
        request(anonymous, "GET", "/api/datamodel/core-preview", expected=401)
    print(
        f"PASS: {len(payload['modules'])} pinned snapshot modules and exact selected bytes"
    )
    return {
        "enabled": True,
        "closure_sha256": payload["closure_sha256"],
        "module_count": len(payload["modules"]),
        "explicit_triples": len(graph),
        "freshness": payload["freshness"],
    }


def verify_corpus(session: requests.Session) -> dict[str, Any]:
    manifest = RUNTIME / "seed-report.json"
    require(manifest.exists(), "The local raw-source fixture manifest is missing.")
    seeded = json.loads(manifest.read_text(encoding="utf-8"))
    source_ids = seeded.get("imported_regest_ids")
    if (
        not isinstance(source_ids, list)
        or not source_ids
        or any(
            not isinstance(identifier, str) or not identifier
            for identifier in source_ids
        )
        or len(set(source_ids)) != len(source_ids)
    ):
        raise RuntimeError(
            "The local seed manifest contains no distinct raw-source fixtures."
        )
    random = request(
        session, "GET", "/api/regests/random", params={"seed": 0, "branch": "main"}
    )
    require(
        bool(random.get("success"))
        and bool(random.get("data", {}).get("full_text"))
        and random.get("type") == "raw"
        and random.get("id") in source_ids,
        "Random selection did not return a seeded raw-source fixture.",
    )
    require(
        random["total_regests"] >= len(seeded["imported_regest_ids"]),
        "The local corpus is smaller than its import receipt.",
    )
    counts: dict[str, int] = {}
    examples: dict[str, dict[str, str | None]] = {}
    for kind in ("raw", "annotated", "ontology"):
        metadata = request(
            session,
            "GET",
            "/api/regests/metadata",
            params={"regest_type": kind, "branch": "main"},
        )
        items = metadata.get("items")
        if not isinstance(items, list):
            raise RuntimeError(f"The {kind} filter returned an invalid item list.")
        total = metadata.get("total")
        if not isinstance(total, int) or isinstance(total, bool) or total < 0:
            raise RuntimeError(f"The {kind} filter returned an invalid total.")
        counts[kind] = total
        if not items:
            if total != 0:
                raise RuntimeError(
                    f"The {kind} filter returned no items for a nonempty result set."
                )
            if kind == "raw":
                raise RuntimeError("No seeded raw-source sample is visible.")
            continue
        if total == 0:
            raise RuntimeError(f"The {kind} filter returned items with a zero total.")
        item: dict[str, Any] | None = None
        for candidate in items:
            if not isinstance(candidate, dict):
                continue
            if kind != "raw" or candidate.get("id") in source_ids:
                item = candidate
                break
        if item is None:
            if kind == "raw":
                raise RuntimeError("The raw filter contains no seeded source fixture.")
            raise RuntimeError(f"The {kind} filter contains an invalid item.")
        version = f"/{item['version']}" if item.get("version") else ""
        result = request(
            session,
            "GET",
            f"/api/regest/{item['id']}{version}",
            params={"branch": "main", "regest_type": kind},
        )
        require(
            result.get("success") is True
            and result.get("type") == kind
            and bool(result.get("data", {}).get("full_text")),
            f"The {kind} example cannot be opened.",
        )
        if kind == "ontology":
            require(
                bool(result["data"].get("ontology")),
                "The ontology example contains no ontology result.",
            )
        examples[kind] = {"id": item["id"], "version": item.get("version")}
    print("PASS: seeded raw-source selection and visible current-result filters")
    return {
        "seeded": True,
        "regests": random["total_regests"],
        "filter_counts": counts,
        "examples": examples,
    }


def verify(session: requests.Session) -> dict[str, Any]:
    frontend = session.get(
        UI + "/login",
        timeout=30,
        allow_redirects=False,
        headers={"Accept": "text/html"},
    )
    require(
        frontend.status_code == 200 and 'id="root"' in frontend.text,
        "The existing frontend is not serving its application page.",
    )
    preflight = session.options(
        API + "/auth/login",
        timeout=30,
        headers={
            "Origin": UI,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
        allow_redirects=False,
    )
    require(
        preflight.status_code == 200
        and preflight.headers.get("Access-Control-Allow-Origin") == UI
        and preflight.headers.get("Access-Control-Allow-Credentials") == "true",
        "Browser-origin CORS/credential configuration failed.",
    )
    print("PASS: frontend page and browser-to-backend origin configuration")
    login(session)
    user = request(session, "GET", "/auth/me")
    require(user["permission_level"] == 0, "Expected an ordinary reader account.")
    print("PASS: local login and ordinary-reader permissions")

    # Exercise the browser's cookie-refresh contract as well as access-token auth.
    csrf = session.cookies.get("csrf_refresh")
    require(bool(csrf), "Login did not set the refresh CSRF cookie.")
    refreshed = request(
        session, "POST", "/auth/refresh", headers={"X-CSRF-Token": csrf}
    )
    session.headers["Authorization"] = "Bearer " + refreshed["access_token"]
    request(session, "GET", "/auth/me")
    print("PASS: persistent session refresh")

    branch = read_source(session, "branch", "main")
    tags = request(
        session, "GET", "/api/github_ontology/tags", params={"branch": "main"}
    )["tags"]
    require(bool(tags), "No main-branch ontology versions are available.")
    tag = tags[0]
    tagged = read_source(session, "tag", tag["scoped_name"])
    repeated = read_source(session, "branch", "main")
    require(
        branch == repeated,
        "Main changed during the check; repeat against a stable source.",
    )
    print(
        f"PASS: main -> {tag['scoped_name']} -> main; both source files and exact hashes"
    )

    selector = {"ref_type": "branch", "ref_name": "main", "project_id": "rg"}
    for override, status in (
        ({"project_id": "other"}, 403),
        ({"ref_name": " "}, 422),
        ({"ref_type": "invalid"}, 422),
    ):
        request(
            session,
            "GET",
            SOURCE_ROUTE,
            expected=status,
            params={**selector, **override},
        )
    with requests.Session() as anonymous:
        anonymous.trust_env = False
        request(anonymous, "GET", SOURCE_ROUTE, expected=401, params=selector)
    print(
        "PASS: other project denied; invalid selections rejected; anonymous access denied"
    )

    core_preview = verify_core_preview(session)
    corpus = verify_corpus(session)
    return {
        "checked_at": datetime.now(UTC).isoformat(),
        "api": API,
        "ui": UI,
        "username": user["username"],
        "ui_version": tag["name"],
        "tag": tag["scoped_name"],
        "main_hashes": branch,
        "tag_hashes": tagged,
        "core_preview": core_preview,
        "corpus": corpus,
        "result": "passed",
    }


def main() -> int:
    try:
        with requests.Session() as session:
            session.trust_env = False
            session.headers["Accept-Language"] = "en"
            result = verify(session)
        REPORT.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(
            f"All checks passed. Open {UI}/login\nLocal credentials: {LOGIN}\nReport: {REPORT}"
        )
        return 0
    except (
        RuntimeError,
        requests.RequestException,
        OSError,
        ValueError,
        KeyError,
    ) as error:
        print(f"WP2 verification failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
