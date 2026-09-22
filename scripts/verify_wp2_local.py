"""Verify WP2 through the real, isolated localhost API; never publish or generate."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
import secrets
import sys

import requests

try:
    from .local_wp2 import API, RUNTIME, UI
except ImportError:
    from local_wp2 import API, RUNTIME, UI


LOGIN = RUNTIME / "login.json"
REPORT = RUNTIME / "verification.json"
SOURCE_ROUTE = "/api/github_ontology/files/by-ref"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def request(
    session: requests.Session, method: str, path: str, expected: int = 200, **kwargs
):
    response = session.request(
        method, API + path, timeout=90, allow_redirects=False, **kwargs
    )
    require(
        response.status_code == expected,
        f"{method} {path}: expected HTTP {expected}, got {response.status_code}. See backend logs.",
    )
    return response.json()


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


def source_hashes(payload: dict) -> dict[str, str]:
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
        (payload.get("ontology_ref") or {}).get("ttl_sha256") == hashes["ttl_processed"],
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


def verify(session: requests.Session) -> dict:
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

    request(
        session,
        "GET",
        f"/api/github_ontology/viewer/{tag['name']}",
        params={"branch": "main"},
    )
    print("PASS: existing frontend's viewer endpoint")
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "api": API,
        "ui": UI,
        "username": user["username"],
        "ui_version": tag["name"],
        "tag": tag["scoped_name"],
        "main_hashes": branch,
        "tag_hashes": tagged,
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
