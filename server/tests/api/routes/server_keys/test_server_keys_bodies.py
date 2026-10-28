"""No response of the server keys API can carry a key, a provider's admin key included
(provider-routes.md PR-3, PR-10)."""

from __future__ import annotations

from dmw.api.routes.server_keys.bodies import (
    ProviderSpendOverviewBody,
    ServerHostBody,
    ServerKeyBody,
    ServerKeyRequestBody,
    ServerKeysOverviewBody,
)
from dmw.kernel.json_forms import compact_json_text

SECRET_FIELDS = (
    "api_key",
    "admin_key",
    "sealed",
    "ciphertext",
    "nonce",
    "device_key",
    "private",
)


def test_response_bodies_have_no_field_that_could_hold_a_key() -> None:
    for body in (ServerKeysOverviewBody, ServerKeyBody, ServerHostBody, ProviderSpendOverviewBody):
        schema = compact_json_text(body.model_json_schema(mode="serialization"))
        assert not [field for field in SECRET_FIELDS if f'"{field}"' in schema], body.__name__


def test_the_key_is_write_only_and_never_echoed() -> None:
    request = ServerKeyRequestBody.model_validate(
        {
            "route_id": "fictional-route",
            "api": "openai",
            "budget_calls": None,
            "budget_tokens": None,
            "api_key": "sk-fictional-key-0000",
        }
    )
    assert "sk-fictional" not in repr(request)
    assert "sk-fictional" not in request.model_dump_json()
