"""The few API calls seeding makes, typed, over any HTTP transport.

Paths are under `/api` (Q-35). A bearer session authenticates every call after `log_in`, so
no CSRF token is needed. Responses are read into small models of the fields seeding uses;
anything else in them is ignored."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from dmw.kernel.json_forms import compact_json_text
from dmw.seeding.failures import SeedingFailedError
from dmw.seeding.review_reads import WITHOUT_BLOCKS, review_path

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.public.corpus import SegmentationConfiguration

API_PATH_PREFIX: Final = "/api"
JSON_MEDIA_TYPE: Final = "application/json"
JSON_LINES_MEDIA_TYPE: Final = "application/x-ndjson"
_HTTP_NOT_FOUND: Final = 404
_HTTP_SUCCESS: Final = range(200, 300)
_CREATED: Final = 201
DMW_LIBRARY_WAIT_SECONDS: Final = 900.0
"""How long a seed waits for the server to install the DMW library at its start: about
three minutes on a PC, longer on a busy one."""
_DMW_LIBRARY_POLL_SECONDS: Final = 5.0


@dataclass(frozen=True, slots=True)
class HttpRequest:
    method: str
    path: str
    """Under `/api`, for example `/api/projects`."""
    query: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None
    content_type: str | None = None
    bearer_token: str | None = None


@dataclass(frozen=True, slots=True)
class HttpResponse:
    status: int
    body: bytes


DMW_LIBRARY_NAME: Final = "DMW library"
"""How seeds name the installation's DMW library (ADR-0037): the project the server loads it
into, marked as the installation's, whatever its name now ("DMW"). Recorded pins keep it."""


class HttpTransport(Protocol):
    def send(self, request: HttpRequest) -> HttpResponse:
        """The server's response; raises `SeedingFailedError` if it cannot be reached."""
        ...


class _Read(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class SignedInUser(_Read):
    id: str
    email: str
    account_role: Literal["member", "administrator"]


class _SessionRead(_Read):
    user: SignedInUser


class _StartedSessionRead(_Read):
    session: _SessionRead
    session_token: str


class ProjectSummary(_Read):
    id: str
    name: str
    installation_owned: bool = False


class _ProjectStartRead(_Read):
    started_at: str


class _DmwLibraryRead(_Read):
    project_id: str | None


class CuratorAssignment(_Read):
    user_id: str
    item_kind: str
    item_id: str | None


class CorpusSummary(_Read):
    corpus_id: str
    name: str
    latest_version: str


class CorpusImportOutcome(_Read):
    version: str
    created_version: bool


class KeyedCommit(_Read):
    """A change set's last write with a retry key, and the head that write left."""

    client_key: str
    head: str


class _HistoryEntryRead(_Read):
    event: str


class ChangeSetSummary(_Read):
    change_set_id: str
    title: str
    state: str
    last_keyed_commit: KeyedCommit | None = None
    history: tuple[_HistoryEntryRead, ...] = ()

    @property
    def events(self) -> tuple[str, ...]:
        """Its state transitions so far, in order."""
        return tuple(entry.event for entry in self.history)


class ItemChange(_Read):
    kind: str
    item_id: str
    new: str | None


class _CheckRunRead(_Read):
    check_run_id: str


class ChangeSetHead(_Read):
    change_set: ChangeSetSummary
    head: str
    items: list[ItemChange]
    checks: _CheckRunRead | None = None


class _OpenFindingsRead(_Read):
    check_run_missing: bool = False
    failing_check_ids: list[str]
    not_runnable_check_ids: list[str]
    conflict_check_missing: bool = False
    conflict_finding_count: int
    open_candidate_count: int = 0
    unchecked_question_ids: list[str] = Field(default_factory=list)
    needs_acknowledgement: bool

    @property
    def only_unchecked_questions(self) -> bool:
        """Open only for questions that check nothing (reviews.md R-3, D-2): no failing,
        missing or unrunnable check, no conflict and no possible duplicate."""
        return bool(self.unchecked_question_ids) and not (
            self.check_run_missing
            or self.failing_check_ids
            or self.not_runnable_check_ids
            or self.conflict_check_missing
            or self.conflict_finding_count
            or self.open_candidate_count
        )


class _ReviewSummaryRead(_Read):
    caller_can_merge: bool


class _ConflictCheckRead(_Read):
    conflict_check_id: str


class ReviewState(_Read):
    review: ChangeSetHead
    summary: _ReviewSummaryRead
    open_findings: _OpenFindingsRead
    conflict_check: _ConflictCheckRead | None = None


class _ItemVersionRead(_Read):
    reference: str


class ProjectContentSummary(_Read):
    latest_version: str
    """`<collection id>@<commit>` of the model's main line."""


class ItemEntry(_Read):
    kind: str
    item_id: str
    name: str
    reference: str


class _ItemListingRead(_Read):
    version: str
    total_item_count: int
    items: list[ItemEntry]


class ItemMadeBy(_Read):
    change_set_id: str
    thread: str | None
    workflow: str | None
    origin_entries: list[str]


class ItemVersionOrigin(_Read):
    reference: str
    introduced_in: str
    made_by: ItemMadeBy | None


class _ItemUsageRead(_Read):
    versions: list[ItemVersionOrigin]


@dataclass(slots=True)
class DmwApiClient:
    transport: HttpTransport
    _bearer_token: str | None = None

    def log_in(self, email: str, password: str) -> SignedInUser:
        body: JsonValue = {"email": email, "password": password, "transport": "bearer"}
        started = self._call("POST", "/accounts/sessions", _StartedSessionRead, json_body=body)
        self._bearer_token = started.session_token
        return started.session.user

    def signed_in_user(self) -> SignedInUser:
        return self._call("GET", "/accounts/sessions/current", _SessionRead).user

    def projects(self) -> list[ProjectSummary]:
        return self._call_list("GET", "/projects", ProjectSummary)

    def project_named(self, name: str) -> ProjectSummary:
        """The project of that name this user sees; `SeedingFailedError` if none."""
        for project in self.projects():
            if project.name == name:
                return project
        message = f"No project named {name!r} is visible to this user."
        raise SeedingFailedError(message)

    def library_named(self, name: str) -> ProjectSummary:
        """The library a seed names: `DMW_LIBRARY_NAME` is the installation's own project,
        which the server loads; any other name is a project of that name."""
        if name != DMW_LIBRARY_NAME:
            return self.project_named(name)
        for project in self.projects():
            if project.installation_owned:
                return project
        message = "The server holds no DMW library yet; it loads it at its start."
        raise SeedingFailedError(message)

    def wait_for_dmw_library(self, *, seconds: float = DMW_LIBRARY_WAIT_SECONDS) -> None:
        """Return once the server has installed the DMW library at this start, so a seed
        builds on and pins the version the release ships, not one still loading (ADR-0037);
        `SeedingFailedError` if it has not within `seconds`."""
        deadline = time.monotonic() + seconds
        while self._call("GET", "/dmw-library", _DmwLibraryRead).project_id is None:
            if time.monotonic() >= deadline:
                message = (
                    f"The server has not installed the DMW library within {seconds:.0f} s; "
                    "it installs it at its start. Seed again once it has."
                )
                raise SeedingFailedError(message)
            time.sleep(_DMW_LIBRARY_POLL_SECONDS)

    def create_project(self, name: str) -> ProjectSummary:
        """A new project made empty: a seed brings its own bindings, which pin the DMW
        library, and starts it once loaded (`start_project`, ADR-0037 D2)."""
        body: JsonValue = {"name": name, "start_with_dmw_library": False}
        return self._call("POST", "/projects", ProjectSummary, json_body=body)

    def start_project(self, project_id: str) -> str:
        """Start the project its seed has loaded, at its latest version, or the version it
        started at already; that version."""
        return self._call("POST", f"/projects/{project_id}/start", _ProjectStartRead).started_at

    def curator_assignments(self, project_id: str) -> list[CuratorAssignment]:
        return self._call_list("GET", f"/projects/{project_id}/curators", CuratorAssignment)

    def assign_curator(self, project_id: str, user_id: str, item_kind: str) -> CuratorAssignment:
        body: JsonValue = {"user_id": user_id, "item_kind": item_kind, "item_id": None}
        return self._call(
            "POST", f"/projects/{project_id}/curators", CuratorAssignment, json_body=body
        )

    def corpora(self, project_id: str) -> list[CorpusSummary]:
        return self._call_list("GET", f"/projects/{project_id}/corpora", CorpusSummary)

    def create_corpus(
        self, project_id: str, name: str, segmentation: SegmentationConfiguration
    ) -> CorpusSummary:
        body: JsonValue = {"name": name, "segmentation": segmentation.model_dump(mode="json")}
        return self._call("POST", f"/projects/{project_id}/corpora", CorpusSummary, json_body=body)

    def import_json_lines(self, corpus_id: str, documents: bytes) -> CorpusImportOutcome:
        """Add or update the documents; others in the corpus stay."""
        request = HttpRequest(
            method="POST",
            path=f"{API_PATH_PREFIX}/corpora/{corpus_id}/imports/json-lines",
            query={"mode": "upsert"},
            body=documents,
            content_type=JSON_LINES_MEDIA_TYPE,
            bearer_token=self._bearer_token,
        )
        response = self.transport.send(request)
        return _read(CorpusImportOutcome, _successful(request.method, request.path, response))

    def item_reference(self, project_id: str, item_id: str) -> str | None:
        """The item's reference in the latest model version, or None if it has none."""
        path = f"/projects/{project_id}/content/items/by-id/{item_id}"
        response = self.transport.send(self._request("GET", path))
        if response.status == _HTTP_NOT_FOUND:
            return None
        return _read(_ItemVersionRead, _successful("GET", path, response)).reference

    def project_content(self, project_id: str) -> ProjectContentSummary:
        return self._call("GET", f"/projects/{project_id}/content", ProjectContentSummary)

    def items(self, project_id: str, version: str) -> list[ItemEntry]:
        """Every item of a model version (its commit ID), page by page."""
        entries: list[ItemEntry] = []
        while True:
            query = {"version": version, "offset": str(len(entries)), "limit": "100"}
            page = self._call(
                "GET", f"/projects/{project_id}/content/items", _ItemListingRead, query=query
            )
            entries.extend(page.items)
            if not page.items or len(entries) >= page.total_item_count:
                return entries

    def item_file(self, reference: str) -> bytes:
        """The exact stored file of an item version."""
        path = f"/content/items/{reference}/file"
        return _successful("GET", path, self.transport.send(self._request("GET", path))).body

    def item_origins(self, project_id: str, item_id: str, version: str) -> list[ItemVersionOrigin]:
        """Every version of the item up to the model version, newest first, each with the
        merged change set that brought it and the Thread and Workflow that change set names."""
        path = f"/projects/{project_id}/content/items/by-id/{item_id}/usage"
        return self._call("GET", path, _ItemUsageRead, query={"version": version}).versions

    def change_sets(self, project_id: str, *, state: str) -> list[ChangeSetSummary]:
        path = f"/projects/{project_id}/content/change-sets"
        return self._call_list("GET", path, ChangeSetSummary, query={"state": state})

    def propose_change_set(
        self,
        project_id: str,
        title: str,
        edits: Sequence[JsonValue],
        *,
        client_key: str | None = None,
    ) -> ChangeSetHead:
        """With `client_key`, a retried proposal returns the same change set, which keeps
        the key with its initial head. Edits that change nothing are refused here."""
        proposed = self.propose_unless_unchanged(project_id, title, edits, client_key=client_key)
        if proposed is None:
            message = f"The change set {title!r} would change nothing."
            raise SeedingFailedError(message)
        return proposed

    def propose_unless_unchanged(
        self, project_id: str, title: str, edits: Sequence[JsonValue], *, client_key: str | None
    ) -> ChangeSetHead | None:
        """The proposed change set; `None` when every edit would store what the project
        holds, so the server opened none (`nothing_to_change`)."""
        body: dict[str, JsonValue] = {"title": title, "edits": list(edits)}
        if client_key is not None:
            body["client_key"] = client_key
        path = f"/projects/{project_id}/content/change-sets"
        request = self._request("POST", path, json_body=body)
        response = _successful("POST", path, self.transport.send(request))
        # 200 instead of 201: `nothing_to_change`, and no change set opened.
        return _read(ChangeSetHead, response) if response.status == _CREATED else None

    def commit_item_edits(
        self,
        change_set_id: str,
        expected_head: str,
        edits: Sequence[JsonValue],
        *,
        client_key: str | None = None,
    ) -> ChangeSetHead:
        """A further commit on an open change set, on the head the caller saw. The change
        set keeps a `client_key` with the head this commit left."""
        body: dict[str, JsonValue] = {"expected_head": expected_head, "edits": list(edits)}
        if client_key is not None:
            body["client_key"] = client_key
        path = f"/content/change-sets/{change_set_id}/commits"
        return self._call("POST", path, ChangeSetHead, json_body=body)

    def review(self, change_set_id: str) -> ReviewState:
        return self._call("GET", review_path(change_set_id), ReviewState, query=WITHOUT_BLOCKS)

    def merge(
        self,
        change_set_id: str,
        reviewed_head: str,
        reason: str,
        *,
        acknowledgement: JsonValue = None,
    ) -> ReviewState:
        """Merge the reviewed head; `acknowledgement` names the check runs and the note a
        curator gave for failing checks or conflicts (R-3)."""
        body: dict[str, JsonValue] = {"reviewed_head": reviewed_head, "reason": reason}
        if acknowledgement is not None:
            body["acknowledgement"] = acknowledgement
        path = f"/content/change-sets/{change_set_id}/merge"
        return self._call("POST", path, ReviewState, json_body=body)

    def json(
        self,
        method: str,
        path: str,
        *,
        json_body: JsonValue = None,
        query: Mapping[str, str] | None = None,
    ) -> JsonValue:
        """The response as JSON, for callers that pass a value on as it is (saved runs)."""
        response = self.transport.send(
            self._request(method, path, query=query, json_body=json_body)
        )
        value: JsonValue = json.loads(_successful(method, path, response).body)
        return value

    def _call[ReadT: _Read](
        self,
        method: str,
        path: str,
        model: type[ReadT],
        *,
        json_body: JsonValue = None,
        query: Mapping[str, str] | None = None,
    ) -> ReadT:
        response = self.transport.send(
            self._request(method, path, query=query, json_body=json_body)
        )
        return _read(model, _successful(method, path, response))

    def _call_list[ReadT: _Read](
        self, method: str, path: str, model: type[ReadT], *, query: Mapping[str, str] | None = None
    ) -> list[ReadT]:
        response = self.transport.send(self._request(method, path, query=query))
        return _read_list(model, _successful(method, path, response))

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, str] | None = None,
        json_body: JsonValue = None,
    ) -> HttpRequest:
        return HttpRequest(
            method=method,
            path=f"{API_PATH_PREFIX}{path}",
            query=query or {},
            body=compact_json_text(json_body).encode() if json_body is not None else None,
            content_type=JSON_MEDIA_TYPE if json_body is not None else None,
            bearer_token=self._bearer_token,
        )


def _successful(method: str, path: str, response: HttpResponse) -> HttpResponse:
    """The response if it succeeded; otherwise `SeedingFailedError` with the problem's code,
    detail (RFC 9457), listed definition problems (path and message) and unresolved
    references, never the request body."""
    if response.status in _HTTP_SUCCESS:
        return response
    try:
        problem = json.loads(response.body)
        code = problem.get("code", "unknown")
        detail = problem.get("detail") or problem.get("title", "")
        details = problem.get("details") or {}
        unresolved = details.get("unresolved")
        if isinstance(unresolved, list):
            detail += " Unresolved: " + ", ".join(map(str, unresolved))
        listed = details.get("problems")
        if isinstance(listed, list):
            detail += "".join(
                f" {entry.get('path')}: {entry.get('message')}"
                for entry in listed
                if isinstance(entry, dict)
            )
    except (ValueError, AttributeError):
        code, detail = "unknown", ""
    message = f"{method} {path} failed with {response.status} {code}: {detail}"
    raise SeedingFailedError(message)


def _read[ReadT: _Read](model: type[ReadT], response: HttpResponse) -> ReadT:
    try:
        return model.model_validate_json(response.body)
    except ValidationError as error:
        message = f"The server answered with an unexpected {model.__name__}: {error}"
        raise SeedingFailedError(message) from error


def _read_list[ReadT: _Read](model: type[ReadT], response: HttpResponse) -> list[ReadT]:
    try:
        entries = json.loads(response.body)
        if not isinstance(entries, list):
            raise TypeError(type(entries).__name__)  # noqa: TRY301 - reported below as one failure
        return [model.model_validate(entry) for entry in entries]
    except (ValueError, TypeError) as error:
        message = f"The server answered with an unexpected list of {model.__name__}: {error}"
        raise SeedingFailedError(message) from error
