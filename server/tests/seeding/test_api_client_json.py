"""The seeding client passes an answer on as it is, and an answer without a body as none."""

from __future__ import annotations

from dataclasses import dataclass

from dmw.seeding import DmwApiClient, HttpRequest, HttpResponse


@dataclass(frozen=True, slots=True)
class _Answering:
    """A transport that gives every request the same answer."""

    answer: HttpResponse

    def send(self, request: HttpRequest) -> HttpResponse:  # noqa: ARG002 - one answer for all
        return self.answer


def test_an_answer_without_a_body_reads_as_none() -> None:
    api = DmwApiClient(_Answering(HttpResponse(status=204, body=b"")))
    assert api.json("POST", "/accounts/groups/g/members", json_body={"user_id": "u"}) is None


def test_an_answer_with_a_body_reads_as_its_json() -> None:
    api = DmwApiClient(_Answering(HttpResponse(status=200, body=b'{"id": "u"}')))
    assert api.json("GET", "/accounts/users/u") == {"id": "u"}
