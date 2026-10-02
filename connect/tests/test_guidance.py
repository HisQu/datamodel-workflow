"""Guidance never upgrades an observed process or executable into authority."""

import asyncio

import pytest

from dmw_connect import client
from dmw_connect.guidance import failure_guidance, provider_guidance, sign_in_guidance, update_guidance
from dmw_connect.setup import SignInResult
from dmw_connect.updates import UpdateResult


def test_sign_in_exit_zero_requires_observed_recheck():
    guidance = sign_in_guidance(SignInResult("openai", "auth_process_exited", exit_code=0))
    assert guidance.state == "auth_process_exited"
    assert guidance.actions == ("recheck",)
    assert guidance.reason_code == "authentication_not_rechecked"


def test_installed_provider_has_no_guessed_updater_authority():
    guidance = provider_guidance({"provider": "google", "installed": True, "auth_state": "signed_in"})
    assert guidance.component == "google"
    assert guidance.actions == ("recheck", "manual_update")
    expired = provider_guidance({"provider": "google", "installed": True, "auth_state": "signed_out"})
    assert expired.actions == ("sign_in", "recheck")


def test_failed_pairing_renews_code_and_unknown_installer_outcome_requires_inspection():
    assert failure_guidance("pairing", "pair").actions == ("renew_pairing", "retry_pairing")
    result = UpdateResult("outcome_unknown", "1.2.3", "a" * 64, 99)
    assert update_guidance(result).actions == ("inspect_native_outcome", "reselect_package")
    assert failure_guidance("connect", "update").actions == ("manual_install", "reselect_package")


@pytest.mark.asyncio
async def test_reconnect_events_are_bounded_and_do_not_include_failure_details(monkeypatch):
    events = []
    async def lost(*args, **kwargs):
        raise OSError("secret diagnostic")
    async def stop(delay):
        assert 0 < delay <= 2
        raise asyncio.CancelledError
    monkeypatch.setattr(client, "connect_once", lost)
    monkeypatch.setattr(client.asyncio, "sleep", stop)
    with pytest.raises(asyncio.CancelledError):
        await client.serve("https://example.org", client.DeviceIdentity("id", "secret"),
                           options=client.ConnectionOptions(maximum_reconnect_seconds=2), observe=events.append)
    assert [event.state for event in events] == ["connecting", "retrying", "stopped"]
    assert "secret" not in repr(events)


@pytest.mark.asyncio
@pytest.mark.parametrize("error,state", [(client.RevokedError, "rejected"), (client.IncompatibleGatewayError, "incompatible")])
async def test_nonrecoverable_connections_do_not_schedule_retry(monkeypatch, error, state):
    events = []
    async def rejected(*args, **kwargs):
        raise error("private diagnostic")
    monkeypatch.setattr(client, "connect_once", rejected)
    with pytest.raises(error):
        await client.serve("https://example.org", client.DeviceIdentity("id", "secret"), observe=events.append)
    assert [event.state for event in events] == ["connecting", state]
