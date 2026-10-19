"""Command line: import a conversion into a running DMW server, chunk by chunk.

    python -m dmw_rg.upload --conversion-directory <output> --email <administrator email>
        [--project-id <id> | --project-name "Repertorium Germanicum"] [--corpus-id <id>]

Logs in with a bearer session (password from `DMW_RG_UPLOAD_PASSWORD` or a prompt), creates
the project and the corpus with the conversion's segmentation unless their IDs are given,
and imports each volume as `upsert` through `POST /api/corpora/{id}/imports/json-lines`,
split further where a volume is over the chunk limits. Each chunk is one corpus version,
made only on the version the previous chunk returned (`expected_version`). Re-running with
`--corpus-id` is safe: unchanged documents create no new version.

`--single-version` sends the whole corpus as one `replace_all` import instead, if it fits.
Only loopback servers are accepted unless `--allow-non-local-server` is given.
Standard library only.
"""

from __future__ import annotations

import argparse
import getpass
import ipaddress
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol

from dmw_rg.conversion_output import (
    ChunkLimits,
    ConversionOutputError,
    chunk_documents,
    open_conversion,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from dmw_rg.conversion_output import ConversionOutput

PASSWORD_ENVIRONMENT_VARIABLE: Final = "DMW_RG_UPLOAD_PASSWORD"  # noqa: S105 - a variable name
JSON_LINES_MEDIA_TYPE: Final = "application/x-ndjson"
DEFAULT_CHUNK_BYTES: Final = 16 * 1024 * 1024
DEFAULT_CHUNK_DOCUMENTS: Final = 10_000
LISTING_PAGE_SIZE: Final = 500
REQUEST_TIMEOUT_SECONDS: Final = 1800
_LOOPBACK_HOST_NAMES: Final = frozenset({"localhost"})


class UploadError(Exception):
    """The server refused a request; the message holds its problem details."""


class JsonApi(Protocol):
    def request_json(
        self,
        method: str,
        route: str,
        *,
        body: bytes | None = None,
        media_type: str = "application/json",
        query: dict[str, str] | None = None,
    ) -> object:
        """The JSON answer of one API request; raise `UploadError` if it is refused."""
        ...


@dataclass(frozen=True, slots=True)
class ApiClient:
    """JSON over HTTP to one server, with one bearer session."""

    origin: str
    api_prefix: str
    session_token: str | None = None

    def with_session(self, session_token: str) -> ApiClient:
        return ApiClient(self.origin, self.api_prefix, session_token)

    def request_json(
        self,
        method: str,
        route: str,
        *,
        body: bytes | None = None,
        media_type: str = "application/json",
        query: dict[str, str] | None = None,
    ) -> object:
        url = f"{self.origin}{self.api_prefix}{route}"
        if query:
            url = f"{url}?{urllib.parse.urlencode(query)}"
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = media_type
        if self.session_token is not None:
            headers["Authorization"] = f"Bearer {self.session_token}"
        request = urllib.request.Request(url, data=body, headers=headers, method=method)  # noqa: S310 - the origin is checked in main
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:  # noqa: S310
                content = response.read()
        except urllib.error.HTTPError as error:
            problem = error.read().decode("utf-8", errors="replace")
            message = f"{method} {route} failed with {error.code}: {problem}"
            raise UploadError(message) from error
        return json.loads(content) if content else None


@dataclass(frozen=True, slots=True)
class UploadTarget:
    """Where the documents go: existing IDs, or names for what to create."""

    project_id: str | None
    project_name: str
    corpus_id: str | None
    corpus_name: str


def upload(
    client: JsonApi,
    conversion: ConversionOutput,
    target: UploadTarget,
    limits: ChunkLimits,
    *,
    single_version: bool,
) -> str:
    """Import the conversion; return the corpus version reached (`<corpus>@<commit>`)."""
    segmentation = json.loads(conversion.segmentation_text)
    project_id, corpus_id = target.project_id, target.corpus_id
    if project_id is None:
        project = _object(
            client.request_json("POST", "/projects", body=_json({"name": target.project_name}))
        )
        project_id = _text(project["id"])
        _report(f"created project {project_id}")
    pending_segmentation: object | None = None
    if corpus_id is None:
        corpus = _object(
            client.request_json(
                "POST",
                f"/projects/{project_id}/corpora",
                body=_json({"name": target.corpus_name, "segmentation": segmentation}),
            )
        )
        corpus_id = _text(corpus["corpus_id"])
        _report(f"created corpus {corpus_id}")
    else:
        corpus = _object(client.request_json("GET", f"/corpora/{corpus_id}"))
        if corpus["segmentation"] != segmentation:
            pending_segmentation = segmentation
            _report("the corpus has another segmentation; the first chunk replaces it")
    version = _text(corpus["latest_version"])

    mode = "replace_all" if single_version else "upsert"
    chunks = _chunks(conversion, limits, single_version=single_version)
    for number, (volume_name, lines) in enumerate(chunks, start=1):
        query = {"mode": mode, "expected_version": _commit_of(version)}
        if pending_segmentation is not None:
            query["segmentation"] = json.dumps(pending_segmentation, separators=(",", ":"))
            pending_segmentation = None
        started = time.perf_counter()
        result = _object(
            client.request_json(
                "POST",
                f"/corpora/{corpus_id}/imports/json-lines",
                body=b"".join(lines),
                media_type=JSON_LINES_MEDIA_TYPE,
                query=query,
            )
        )
        version = _text(result["version"])
        _report(
            f"chunk {number} ({volume_name}, {len(lines)} documents): "
            f"{_count(result, 'added_item_ids')} added, "
            f"{_count(result, 'modified_item_ids')} modified, "
            f"{_count(result, 'unchanged_item_ids')} unchanged, "
            f"{_count(result, 'removed_item_ids')} removed, "
            f"{time.perf_counter() - started:.1f} s -> {version}"
        )
    return version


def count_documents(client: JsonApi, version: str) -> int:
    corpus_id, _, commit = version.partition("@")
    listing = _object(
        client.request_json(
            "GET",
            f"/corpora/{corpus_id}/versions/{commit}/documents",
            query={"offset": "0", "limit": "1"},
        )
    )
    count = listing["total_document_count"]
    if not isinstance(count, int):
        message = "The document listing has no total count."
        raise UploadError(message)
    return count


def _chunks(
    conversion: ConversionOutput, limits: ChunkLimits, *, single_version: bool
) -> Iterator[tuple[str, list[bytes]]]:
    if single_version:
        lines = (line for volume in conversion.volumes for line in volume.documents.lines())
        chunks = chunk_documents(lines, limits, line_of=_itself)
        only_chunk = next(chunks, None)
        if next(chunks, None) is not None:
            message = "the corpus does not fit one import; raise the chunk limits or drop "
            raise UploadError(message + "--single-version")
        if only_chunk is not None:
            yield "all volumes", only_chunk
        return
    for volume in conversion.volumes:
        for chunk in chunk_documents(volume.documents.lines(), limits, line_of=_itself):
            yield volume.name, chunk


def _itself(line: bytes) -> bytes:
    return line


def _commit_of(version: str) -> str:
    return version.partition("@")[2]


def _json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        message = "The server's answer is not a JSON object."
        raise UploadError(message)
    return {str(name): member for name, member in value.items()}


def _text(value: object) -> str:
    if not isinstance(value, str):
        message = "The server's answer lacks an expected text field."
        raise UploadError(message)
    return value


def _count(result: dict[str, object], name: str) -> int:
    value = result.get(name)
    return len(value) if isinstance(value, list) else 0


def _report(line: str) -> None:
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def _is_loopback(origin: str) -> bool:
    host = urllib.parse.urlsplit(origin).hostname or ""
    if host in _LOOPBACK_HOST_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import an RG conversion into a DMW server.")
    parser.add_argument("--conversion-directory", type=Path, required=True)
    parser.add_argument("--server", default="http://127.0.0.1:8000", help="The server's origin.")
    parser.add_argument("--api-prefix", default="/api", help="Where the server mounts its API.")
    parser.add_argument("--email", required=True, help="An account that may create projects.")
    parser.add_argument("--project-id", default=None, help="Use this project; else create one.")
    parser.add_argument("--project-name", default="Repertorium Germanicum")
    parser.add_argument(
        "--corpus-id", default=None, help="Import into this corpus; else create one."
    )
    parser.add_argument("--corpus-name", default="Repertorium Germanicum")
    parser.add_argument("--chunk-bytes", type=int, default=DEFAULT_CHUNK_BYTES)
    parser.add_argument("--chunk-documents", type=int, default=DEFAULT_CHUNK_DOCUMENTS)
    parser.add_argument("--single-version", action="store_true")
    parser.add_argument("--allow-non-local-server", action="store_true")
    parsed = parser.parse_args(arguments)

    origin = parsed.server.rstrip("/")
    if urllib.parse.urlsplit(origin).scheme not in {"http", "https"}:
        sys.stderr.write("error: --server must be an http or https origin\n")
        return 2
    if not _is_loopback(origin) and not parsed.allow_non_local_server:
        sys.stderr.write(
            f"error: {origin} is not a loopback address; pass --allow-non-local-server "
            "only for a server you mean to fill\n"
        )
        return 2
    try:
        conversion = open_conversion(parsed.conversion_directory)
    except ConversionOutputError as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    password = os.environ.get(PASSWORD_ENVIRONMENT_VARIABLE) or getpass.getpass("Password: ")
    client = ApiClient(origin=origin, api_prefix=parsed.api_prefix)
    started = time.perf_counter()
    try:
        session = _object(
            client.request_json(
                "POST",
                "/accounts/sessions",
                body=_json({"email": parsed.email, "password": password, "transport": "bearer"}),
            )
        )
        client = client.with_session(_text(session["session_token"]))
        try:
            version = upload(
                client,
                conversion,
                UploadTarget(
                    project_id=parsed.project_id,
                    project_name=parsed.project_name,
                    corpus_id=parsed.corpus_id,
                    corpus_name=parsed.corpus_name,
                ),
                ChunkLimits(parsed.chunk_bytes, parsed.chunk_documents),
                single_version=parsed.single_version,
            )
            stored = count_documents(client, version)
        finally:
            client.request_json("DELETE", "/accounts/sessions/current")
    except (UploadError, urllib.error.URLError, ValueError) as error:
        sys.stderr.write(f"error: {error}\n")
        return 1
    _report(
        f"done in {time.perf_counter() - started:.1f} s: {version} holds {stored} documents "
        f"(conversion: {conversion.document_count})"
    )
    return 0 if stored >= conversion.document_count else 1


if __name__ == "__main__":
    sys.exit(main())
