"""M3-9-C11: first OIDC sign-in returns to the requested resource and query."""

from http.cookies import SimpleCookie

import pytest
from test_gateway import Rig
from test_gateway import rig as gateway_rig

rig = gateway_rig


def test_oidc_restores_target_for_its_state_and_consumes_cookie(rig: Rig) -> None:
    # Spec: M3-9-C11 preserves the original resource through the first DMW sign-in.
    target = "/resource/?uri=urn%3Afictional%3Afactoid&view=details"
    rig.state.rs_location = "https://fictional-issuer.example/oauth2/auth?state=fictional-one"
    _, headers, _ = rig.request("GET", target, b"")
    cookie = SimpleCookie()
    for key, value in headers:
        if key.lower() == "set-cookie":
            cookie.load(value)
    returned = [value for key, value in cookie.items() if key.startswith("dmw_rs_return_")]
    assert len(returned) == 1
    saved = returned[0]
    assert saved["httponly"] and saved["samesite"] == "Lax"
    assert saved["path"] == "/sso/callback"
    rig.state.rs_location = "/resource/:ThinkingFrames"
    status, headers, _ = rig.request(
        "GET",
        "/sso/callback?code=fictional-code&state=fictional-one",
        b"",
        {"Cookie": saved.OutputString(attrs=[])},
    )
    assert status == 302
    assert dict(headers)["Location"] == target
    assert any("Max-Age=0" in value for key, value in headers if key.lower() == "set-cookie")
    _, wrong_state_headers, _ = rig.request(
        "GET",
        "/sso/callback?code=fictional-code&state=fictional-two",
        b"",
        {"Cookie": saved.OutputString(attrs=[])},
    )
    assert dict(wrong_state_headers)["Location"] == "/resource/:ThinkingFrames"
    rig.state.rs_location = "/login?error=oidc-failed"
    _, failure_headers, _ = rig.request(
        "GET",
        "/sso/callback?code=bad-code&state=fictional-one",
        b"",
        {"Cookie": saved.OutputString(attrs=[])},
    )
    assert dict(failure_headers)["Location"] == "/login?error=oidc-failed"


@pytest.mark.parametrize(
    "target", ["//evil.example/resource/", "/resource/\\evil", "/resource/%0d%0aLocation:evil"]
)
def test_unsafe_return_targets_are_ignored(rig: Rig, target: str) -> None:
    rig.state.rs_location = "https://fictional-issuer.example/oauth2/auth?state=fictional"
    _, headers, _ = rig.request("GET", target, b"")
    assert not any(
        "dmw_rs_return_" in value for key, value in headers if key.lower() == "set-cookie"
    )
