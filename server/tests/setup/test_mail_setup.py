"""`just mail-setup` and `just mail-test` (scripts/mail_setup.py): mail is an installation
setting, kept in the git-ignored local configuration, the key never shown. Fakes only."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import TYPE_CHECKING, Final, override

import pytest

from dmw.kernel.config import EmailSenderKind, load_settings
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from types import ModuleType

    from dmw.accounts.email.messages import RenderedEmail

SCRIPTS: Final = Path(__file__).resolve().parents[3] / "scripts"
FICTIONAL_KEY: Final = "re_fictional_test_key_0123456789"
FROM_ADDRESS: Final = "DMW <dmw@example.invalid>"


@pytest.fixture
def mail_setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    local_setup = importlib.import_module("local_setup")
    module = importlib.import_module("mail_setup")
    monkeypatch.setattr(local_setup, "SERVER_CONFIGURATION_FILE", tmp_path / "dmw.local.toml")
    monkeypatch.setattr(local_setup, "COMPOSE_ENVIRONMENT_FILE", tmp_path / "compose.env")
    monkeypatch.setenv("RESEND_API_KEY", FICTIONAL_KEY)
    monkeypatch.delenv("MAIL_FROM", raising=False)
    (tmp_path / "dmw.local.toml").write_text("[server]\nport = 8000\n", encoding="utf-8")
    (tmp_path / "compose.env").write_text("DMW_SERVER__PORT=8000\n", encoding="utf-8")
    return module


def _sender(mail_setup: ModuleType) -> EmailSenderKind:
    local_setup = mail_setup.local_setup
    settings = load_settings(local_configuration_file=local_setup.SERVER_CONFIGURATION_FILE)
    return settings.accounts.email.sender


def test_mail_setup_writes_resend_into_the_local_configuration_only(
    mail_setup: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    result = mail_setup.set_up_mail(
        from_address=FROM_ADDRESS, installation_name="DMW test", switch_off=False
    )

    assert result == 0
    local_setup = mail_setup.local_setup
    settings = load_settings(local_configuration_file=local_setup.SERVER_CONFIGURATION_FILE)
    email = settings.accounts.email
    assert email.sender is EmailSenderKind.RESEND
    assert email.from_address == FROM_ADDRESS
    assert email.installation_name == "DMW test"
    assert email.resend_api_key.get_secret_value() == FICTIONAL_KEY
    compose = local_setup.COMPOSE_ENVIRONMENT_FILE.read_text(encoding="utf-8")
    assert "DMW_ACCOUNTS__EMAIL__SENDER=resend" in compose
    assert f"DMW_ACCOUNTS__EMAIL__RESEND_API_KEY={FICTIONAL_KEY}" in compose
    assert "DMW_SERVER__PORT=8000" in compose
    output = capsys.readouterr()
    assert FICTIONAL_KEY not in output.out + output.err


def test_running_it_again_replaces_the_key_and_off_switches_back_to_none(
    mail_setup: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    mail_setup.set_up_mail(from_address=FROM_ADDRESS, installation_name=None, switch_off=False)
    monkeypatch.setenv("RESEND_API_KEY", "re_second_fictional_key_9876543210")
    assert mail_setup.set_up_mail(from_address=None, installation_name=None, switch_off=False) == 0
    local_setup = mail_setup.local_setup
    text = local_setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")
    assert text.count("[accounts.email]") == 1
    assert "re_second_fictional_key_9876543210" in text
    assert FICTIONAL_KEY not in text

    assert mail_setup.set_up_mail(from_address=None, installation_name=None, switch_off=True) == 0
    assert _sender(mail_setup) is EmailSenderKind.NONE
    assert "re_second_fictional_key_9876543210" not in (
        local_setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")
        + local_setup.COMPOSE_ENVIRONMENT_FILE.read_text(encoding="utf-8")
    )
    assert "[server]" in local_setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")


def test_a_bad_sender_address_is_refused_without_echoing_the_key(
    mail_setup: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    result = mail_setup.set_up_mail(
        from_address="not an address <", installation_name=None, switch_off=False
    )

    assert result == 1
    assert "[accounts.email]" not in (
        mail_setup.local_setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")
    )
    output = capsys.readouterr()
    assert "from_address" in output.out
    assert FICTIONAL_KEY not in output.out + output.err


def test_configure_local_keeps_the_mail_settings(mail_setup: ModuleType) -> None:
    mail_setup.set_up_mail(from_address=FROM_ADDRESS, installation_name=None, switch_off=False)
    local_setup = mail_setup.local_setup
    server_text = local_setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")
    compose_text = local_setup.COMPOSE_ENVIRONMENT_FILE.read_text(encoding="utf-8")

    without_table, table = local_setup.split_email_table(server_text)
    lines = local_setup.email_environment_lines(compose_text)

    assert "[accounts.email]" not in without_table
    assert "[server]" in without_table
    assert f'resend_api_key = "{FICTIONAL_KEY}"' in table
    assert len(lines) == 4
    assert all(line.startswith("DMW_ACCOUNTS__EMAIL__") for line in lines)
    assert local_setup.split_email_table("[server]\nport = 1\n") == ("[server]\nport = 1\n", "")


class _RecordingResend:
    sent: list[RenderedEmail]

    def __init__(self, _settings: object) -> None:
        pass

    async def send(self, email: RenderedEmail) -> None:
        type(self).sent.append(email)


class _RefusingResend(_RecordingResend):
    @override
    async def send(self, email: RenderedEmail) -> None:
        del email
        raise DmwError(
            ErrorCode.DEPENDENCY_UNAVAILABLE,
            "The mail service did not take the email (HTTP 403: The domain is not verified).",
        )


def test_mail_test_sends_one_mail_and_reports_the_refusal(
    mail_setup: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert mail_setup.send_test_mail("Kim@Example.org") == 1
    assert "Mail is off" in capsys.readouterr().out

    mail_setup.set_up_mail(from_address=FROM_ADDRESS, installation_name=None, switch_off=False)
    capsys.readouterr()
    _RecordingResend.sent = []
    monkeypatch.setattr(mail_setup, "ResendEmailSender", _RecordingResend)
    assert mail_setup.send_test_mail("Kim@Example.org") == 0
    [mail] = _RecordingResend.sent
    assert mail.to == "kim@example.org"
    assert FICTIONAL_KEY not in mail.text + mail.html + mail.subject

    monkeypatch.setattr(mail_setup, "ResendEmailSender", _RefusingResend)
    assert mail_setup.send_test_mail("kim@example.org") == 1
    output = capsys.readouterr().out
    assert "HTTP 403: The domain is not verified" in output
    assert FICTIONAL_KEY not in output


def test_the_platform_default_sends_no_mail() -> None:
    assert (
        load_settings(local_configuration_file=None).accounts.email.sender is EmailSenderKind.NONE
    )
