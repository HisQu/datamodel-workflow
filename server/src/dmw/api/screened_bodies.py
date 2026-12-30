"""The one place where what a person sends to a Run's routes is checked for known key forms,
before any service stores it (threads.md T-16, NFR-6).

It is a dependency of the routers, after their sign-in, so a new route or a new field of a body
is checked without anyone remembering it. Words the server passes on later, such as a planned
batch's values, are not checked again: work already begun keeps running.

No `from __future__ import annotations`: FastAPI reads the annotations of dependencies at
runtime.
"""

import asyncio
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from fastapi import Request
from fastapi.exceptions import RequestValidationError

from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources

_DRAFT_VALUE: Final = MappingProxyType(
    {"input_values": "a draft value: the question stores nothing; the write after it is checked"}
)
_STRUCTURED_RESULT: Final = MappingProxyType(
    {"result": "a structured result: the step's output checks read it"}
)

UNSCREENED_FIELDS: Final[Mapping[str, Mapping[str, str]]] = MappingProxyType(
    {
        "/projects/{project_id}/threads/start-preparation": _DRAFT_VALUE,
        "/threads/{thread_id}/step-plans": _DRAFT_VALUE,
        "/threads/{thread_id}/prompt-parts": _DRAFT_VALUE,
        "/threads/{thread_id}/workflow-switch": _DRAFT_VALUE,
        "/threads/{thread_id}/human-inputs": _STRUCTURED_RESULT,
        "/threads/{thread_id}/talks": _STRUCTURED_RESULT,
        "/projects/{project_id}/threads/imports": MappingProxyType(
            {"recording": "a recorded Run: the import's own checks admit it"}
        ),
    }
)
"""By route, the body fields with a rule of their own: what each is, and what decides it."""

SCREENED_BODY_REFUSED: Final = problem_response_documentation(
    "`request_validation_failed`, `secret_detected` or `invalid_value`."
)
"""The 422 of a route outside the Thread routes that screens its body, for its documentation."""


async def screened_body(request: Request) -> None:
    """`secret_detected` if the request's JSON body holds a known key form. A body that is no
    JSON object passes: the route's own reading refuses it. One with half a character is refused
    here, as that reading refuses a text field: no pattern can read it."""
    try:
        body = await request.json()
    except (ValueError, RecursionError):
        return
    if isinstance(body, dict):
        left_out = UNSCREENED_FIELDS.get(request.scope["route"].path, {})
        screened = {name: value for name, value in body.items() if name not in left_out}
        try:
            screening = application_resources(request).threads.screening
            await asyncio.to_thread(screening.reject_secrets_in, screened)  # a large body is long
        except UnicodeEncodeError as error:
            broken = {"type": "string_unicode", "loc": ("body",), "msg": "Not valid Unicode text."}
            raise RequestValidationError([broken]) from error
