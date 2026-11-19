"""A problem report's pictures (F13): the reporter adds them, each its bytes alone, within the
kernel's rule (PNG, JPEG or WebP by their first bytes, at most 2 MB) and at most 5 per issue;
whoever may read the issue's project sees them, served as images under DMW's own name; the one
who added a picture, or whoever manages the installation, removes it. Fictional
people and bytes only."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from tests.api.routes.accounts.test_accounts_routes import _assert_problem
from tests.api.test_dmw_library import _dmw_project, _installing, _pins, _wait_for
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.content.versioning.test_change_set_routes import _project_with_reader

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    import httpx2 as httpx
    from fastapi.testclient import TestClient

pytestmark = pytest.mark.mongo_integration

NO_SUCH_ISSUE = "01934f6e-0000-7000-8000-00000000c001"
TWO_MEGABYTES = 2 * 1024 * 1024  # F13 and F14: "at most 2 MB", in binary megabytes
PNG = b"\x89PNG\r\n\x1a\n" + b"\x01" * 64
SVG = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"
HTML = b"<!doctype html><script>alert(1)</script>"


class _Installation:
    """The installation's DMW project, its administrator and a member who may not open it."""

    def __init__(self, client: TestClient) -> None:
        self.other, self.administrator, _, self.member = _project_with_reader(client)
        _wait_for(partial(_pins, client, self.administrator, self.other))
        library = _dmw_project(client, self.administrator)
        assert library is not None
        self.dmw = str(library["id"])
        self.client = client

    def report(self, by: dict[str, str]) -> str:
        reported = self.client.post(
            "/api/problem-reports", json={"title": "Saving froze", "body": "It froze."}, headers=by
        )
        assert reported.status_code == 201, reported.text
        issue_id: str = reported.json()["issue_id"]
        return issue_id

    def add(
        self, issue_id: str, content: bytes, by: dict[str, str], **headers: str
    ) -> httpx.Response:
        return self.client.post(
            f"/api/problem-reports/{issue_id}/images", content=content, headers=by | headers
        )

    def listed_images(self) -> list[dict[str, object]]:
        listed = self.client.get(f"/api/projects/{self.dmw}/issues", headers=self.administrator)
        assert listed.status_code == 200, listed.text
        images: list[dict[str, object]] = listed.json()[0]["images"]
        return images


@pytest.fixture
def installation(tmp_path: Path) -> Iterator[_Installation]:
    settings = mongo_test_settings(tmp_path)
    try:
        with _installing(settings, tmp_path) as client:
            yield _Installation(client)
    finally:
        release_test_database(settings)


def test_the_reporter_adds_a_picture_and_who_reads_the_project_sees_it(
    installation: _Installation,
) -> None:
    issue_id = installation.report(by=installation.member)
    added = installation.add(issue_id, PNG, by=installation.member)
    assert added.status_code == 201, added.text
    image_id = added.json()["image_id"]
    assert [image["image_id"] for image in installation.listed_images()] == [image_id]

    address = f"/api/issues/{issue_id}/images/{image_id}"
    shown = installation.client.get(address, headers=installation.administrator)
    assert shown.status_code == 200, shown.text
    assert shown.content == PNG
    assert shown.headers["content-type"] == "image/png"
    assert shown.headers["x-content-type-options"] == "nosniff"
    assert shown.headers["content-disposition"] == f'inline; filename="{image_id}.png"'
    # Who may read the project can change, so no copy is used without asking again.
    assert shown.headers["cache-control"] == "private, no-cache"
    # The reporter may not open the DMW project, so not its pictures either.
    _assert_problem(
        installation.client.get(address, headers=installation.member),
        status=403,
        code="permission_denied",
    )
    # Only the one who opened the issue adds pictures to it.
    _assert_problem(
        installation.add(issue_id, PNG, by=installation.administrator),
        status=403,
        code="permission_denied",
    )


def test_a_picture_is_its_bytes_within_the_limits(installation: _Installation) -> None:
    issue_id = installation.report(by=installation.member)
    member = installation.member
    # The declared type does not count; the first bytes do. No SVG, no page.
    for refused in (SVG, HTML):
        _assert_problem(
            installation.add(issue_id, refused, by=member, **{"Content-Type": "image/png"}),
            status=422,
            code="invalid_value",
        )
    too_large = PNG + b"\x00" * (TWO_MEGABYTES - len(PNG) + 1)
    _assert_problem(
        installation.add(issue_id, too_large, by=member), status=413, code="content_limit_exceeded"
    )
    for _ in range(5):
        assert installation.add(issue_id, PNG, by=member).status_code == 201
    _assert_problem(installation.add(issue_id, PNG, by=member), status=422, code="invalid_value")
    assert len(installation.listed_images()) == 5


def test_the_one_who_added_it_or_an_administrator_removes_a_picture(
    installation: _Installation,
) -> None:
    client, member, administrator = (
        installation.client,
        installation.member,
        installation.administrator,
    )
    by_member = installation.report(by=member)
    first = installation.add(by_member, PNG, by=member).json()["image_id"]
    second = installation.add(by_member, PNG, by=member).json()["image_id"]
    by_administrator = installation.report(by=administrator)
    theirs = installation.add(by_administrator, PNG, by=administrator).json()["image_id"]

    _assert_problem(
        client.delete(f"/api/problem-reports/{by_administrator}/images/{theirs}", headers=member),
        status=403,
        code="permission_denied",
    )
    assert (
        client.delete(
            f"/api/problem-reports/{by_member}/images/{first}", headers=member
        ).status_code
        == 204
    )
    removed = client.delete(
        f"/api/problem-reports/{by_member}/images/{second}", headers=administrator
    )
    assert removed.status_code == 204
    _assert_problem(
        client.get(f"/api/issues/{by_member}/images/{second}", headers=administrator),
        status=404,
        code="resource_not_found",
    )


def test_these_routes_write_to_problem_reports_only(installation: _Installation) -> None:
    client, administrator = installation.client, installation.administrator
    opened = client.post(
        f"/api/projects/{installation.other}/issues",
        json={
            "subject_kind": "ontology_term",
            "subject": "https://example.org/fictional#Letter",
            "title": "A fictional issue in another project",
            "body": "",
        },
        headers=administrator,
    )
    assert opened.status_code == 201, opened.text
    elsewhere = opened.json()["issue"]["issue_id"]
    # Its opener may do anything in that project; it is still no problem report, and the answer
    # says no more than it does for an issue that does not exist.
    refused = _assert_problem(
        installation.add(elsewhere, PNG, by=administrator), status=404, code="resource_not_found"
    )
    missing = _assert_problem(
        installation.add(NO_SUCH_ISSUE, PNG, by=administrator),
        status=404,
        code="resource_not_found",
    )
    assert refused["detail"] == missing["detail"]
    assert _without_issue_id(refused) == _without_issue_id(missing)


def _without_issue_id(problem: dict[str, object]) -> dict[str, object]:
    details = problem["details"]
    assert isinstance(details, dict)
    return {key: value for key, value in details.items() if key != "issue_id"}
