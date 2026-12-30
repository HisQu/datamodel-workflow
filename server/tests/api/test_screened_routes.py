"""Spec: threads.md T-16. Every route that writes to a Run screens the body a person sends, after
their sign-in; a field with a rule of its own is one the route takes, and says what decides it.
A new Thread route fails here until it is screened. Pure: the application's own routes, no
database."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from fastapi.routing import iter_route_contexts

from dmw.api.application import create_app
from dmw.api.paths import API_PATH_PREFIX
from dmw.api.screened_bodies import UNSCREENED_FIELDS

if TYPE_CHECKING:
    from fastapi.routing import RouteContext

    from dmw.kernel.config import DmwSettings

WRITES: Final = frozenset({"POST", "PUT", "PATCH"})
REASON_A_RUN_RECORDS: Final = {
    "/content/change-sets/{change_set_id}/decisions",
    "/content/change-sets/{change_set_id}/merge",
    "/content/corpus-change-sets/{change_set_id}/merge",
    "/content/corpus-change-sets/{change_set_id}/scrap",
}
OWN_RULES: Final = {
    ("/projects/{project_id}/threads/start-preparation", "input_values", "a draft value"),
    ("/threads/{thread_id}/step-plans", "input_values", "a draft value"),
    ("/threads/{thread_id}/prompt-parts", "input_values", "a draft value"),
    ("/threads/{thread_id}/workflow-switch", "input_values", "a draft value"),
    ("/threads/{thread_id}/human-inputs", "result", "a structured result"),
    ("/threads/{thread_id}/talks", "result", "a structured result"),
    ("/projects/{project_id}/threads/imports", "recording", "a recorded Run"),
}
"""Every field with a rule of its own: a new one is a decision, made here too."""


@pytest.fixture
def written(unreachable_mongo_settings: DmwSettings) -> list[tuple[str, RouteContext]]:
    """The Thread routes that write, and those whose reason a Run records, each with its path."""
    return [
        (path, route)
        for route in iter_route_contexts(create_app(unreachable_mongo_settings).routes)
        if WRITES & set(route.methods or ())
        and (path := str(route.path).removeprefix(API_PATH_PREFIX))
        and (
            route.endpoint.__module__.startswith("dmw.api.routes.threads.")
            or path in REASON_A_RUN_RECORDS
        )
    ]


def test_every_route_that_writes_to_a_run_screens_its_body_after_the_sign_in(
    written: list[tuple[str, RouteContext]],
) -> None:
    assert {path for path, _ in written} > REASON_A_RUN_RECORDS, "the Thread routes are found too"

    unscreened = [
        path
        for path, route in written
        if [each.call.__name__ for each in route.dependant.dependencies[:2]]
        not in (["thread_caller", "screened_body"], ["content_caller", "screened_body"])
    ]

    assert unscreened == []


def test_each_field_with_a_rule_of_its_own_is_one_the_route_takes_and_says_what_decides_it(
    written: list[tuple[str, RouteContext]],
) -> None:
    fields = [
        (path, name, why) for path, left in UNSCREENED_FIELDS.items() for name, why in left.items()
    ]

    assert {(path, name, why.partition(":")[0]) for path, name, why in fields} == OWN_RULES
    for path, name, _ in fields:
        (body,) = dict(written)[path].dependant.body_params
        assert name in body.field_info.annotation.model_fields, (path, name)
