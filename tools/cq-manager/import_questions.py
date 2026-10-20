"""Submit a local CQ Manager CSV to DMW's review-only import route. No live CQ connection."""

from __future__ import annotations

# ruff: noqa: T201 - command-line feedback
import argparse
import getpass
import json
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def post(server: str, path: str, body: dict[str, object], token: str | None = None) -> object:
    headers = {"Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(  # noqa: S310 - HTTP(S) URL validated by main
        f"{server.rstrip('/')}/api{path}",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urlopen(request, timeout=120) as response:  # noqa: S310 - validated HTTP(S)
        return json.load(response)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", required=True)
    parser.add_argument("--project", required=True, help="DMW project UUID")
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--export-date", required=True, type=date.fromisoformat)
    parser.add_argument("--email", required=True, help="DMW account with propose_change")
    args = parser.parse_args()
    if urlsplit(args.server).scheme not in {"http", "https"}:
        parser.error("--server must be an HTTP or HTTPS URL")
    # Read the opted-in file once; never connect to a CQ Manager or its database.
    csv = args.file.read_text(encoding="utf-8-sig")
    try:
        session = post(
            args.server,
            "/accounts/sessions",
            {
                "email": args.email,
                "password": getpass.getpass("DMW password: "),
                "transport": "bearer",
            },
        )
        if not isinstance(session, dict) or not isinstance(session.get("session_token"), str):
            message = "DMW returned no bearer session."
            raise SystemExit(message)
        token = session["session_token"]
        try:
            proposed = post(
                args.server,
                f"/projects/{args.project}/content/competency-question-imports",
                {"csv": csv, "export_date": args.export_date.isoformat()},
                token,
            )
            if proposed is None:
                print("No new original IDs; no proposal opened.")
            elif isinstance(proposed, dict):
                change_set = proposed["change_set"]["change_set_id"]
                print(f"Proposed change set {change_set}. Open Reviews in DMW; main is unchanged.")
        finally:
            # Login is short-lived; delete the bearer session after this operation.
            request = Request(  # noqa: S310 - validated HTTP(S)
                f"{args.server.rstrip('/')}/api/accounts/sessions/current",
                headers={"Authorization": f"Bearer {token}"},
                method="DELETE",
            )
            with urlopen(request, timeout=30):  # noqa: S310 - validated HTTP(S)
                pass
    except HTTPError as error:
        message = f"DMW refused the request (HTTP {error.code})."
        raise SystemExit(message) from error


if __name__ == "__main__":
    main()
