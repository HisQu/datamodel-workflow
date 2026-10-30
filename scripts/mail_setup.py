"""Mail for this installation: `just mail-setup` and `just mail-test` (README.md, "Set up").

Mail is an installation setting. The platform default sends none (`accounts.email.sender =
"none"`); an installation that has a Resend account switches it on here. The values go into
the git-ignored local configuration `.local/dmw/dmw.local.toml` (and `compose.env` for
Path B), owner-only like the MongoDB passwords. The API key is read with hidden input or
from `RESEND_API_KEY` (v1's variable); it is never printed, logged or put in a tracked file.

Run in the server's environment (the justfile does): the entries are checked with the
server's own `EmailSettings`, and the test mail goes through the server's own sender.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import sys
import tomllib
from typing import TYPE_CHECKING, Final

import local_setup
from pydantic import SecretStr, ValidationError

from dmw.accounts import EmailTemplate, RenderedEmail
from dmw.accounts.adapters.resend_email_sender import ResendEmailSender
from dmw.kernel.config import EmailSenderKind, EmailSettings, load_settings
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from collections.abc import Sequence

API_KEY_VARIABLE: Final = "RESEND_API_KEY"
FROM_ADDRESS_VARIABLE: Final = "MAIL_FROM"
"""v1's names for the key and the sender address."""
DEFAULT_INSTALLATION_NAME: Final = "DMW"
SENDER_PROMPT: Final = 'Sender address on your Resend domain, such as "DMW <dmw@example.org>": '
KEY_PROMPT: Final = "Resend API key (typing is hidden): "


def set_up_mail(
    *, from_address: str | None, installation_name: str | None, switch_off: bool
) -> int:
    if not local_setup.SERVER_CONFIGURATION_FILE.is_file():
        sys.stdout.write("No local configuration yet. Run `just configure-local` first.\n")
        return 1
    previous = _previous_settings()
    if switch_off:
        settings = {**previous, "sender": EmailSenderKind.NONE.value, "resend_api_key": ""}
    else:
        key = os.environ.get(API_KEY_VARIABLE) or getpass.getpass(KEY_PROMPT)
        settings = {
            "sender": EmailSenderKind.RESEND.value,
            "from_address": from_address
            or os.environ.get(FROM_ADDRESS_VARIABLE)
            or previous.get("from_address")
            or input(SENDER_PROMPT),
            "installation_name": installation_name
            or previous.get("installation_name")
            or DEFAULT_INSTALLATION_NAME,
            "resend_api_key": key.strip() or previous.get("resend_api_key", ""),
        }
    problem = _problem_with(settings)
    if problem is not None:
        sys.stdout.write(f"Not written: {problem}\n")
        return 1
    _write_settings(settings)
    if switch_off:
        sys.stdout.write("Mail is off (sender none). Restart the server.\n")
    else:
        sys.stdout.write(
            f"Mail goes through Resend from {settings['from_address']}. The key is stored in "
            f"{local_setup.SERVER_CONFIGURATION_FILE.name} (owner only, not shown).\n"
            "Restart the server, then check with `just mail-test you@example.org`.\n"
        )
    return 0


def send_test_mail(recipient: str) -> int:
    settings = load_settings(local_configuration_file=local_setup.SERVER_CONFIGURATION_FILE)
    email = settings.accounts.email
    if email.sender is not EmailSenderKind.RESEND:
        sys.stdout.write("Mail is off (sender none). Run `just mail-setup` first.\n")
        return 1
    test_mail = RenderedEmail(
        template=EmailTemplate.ACCOUNT_APPROVED,  # Only labels the mail for the recording sender.
        to=recipient.strip().lower(),
        subject=f"Mail test · {email.installation_name}",
        text=f"This is a test mail from {email.installation_name}. Mail works.",
        html=f"<p>This is a test mail from {email.installation_name}. Mail works.</p>",
        link="",
    )
    try:
        asyncio.run(ResendEmailSender(email).send(test_mail))
    except DmwError as error:
        sys.stdout.write(f"Resend did not take the test mail: {error.message}\n")
        return 1
    sys.stdout.write(f"Resend took the test mail for {test_mail.to}. Look in that inbox.\n")
    return 0


def _previous_settings() -> dict[str, str]:
    text = local_setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8")
    table = local_setup.split_email_table(text)[1]
    email = tomllib.loads(table).get("accounts", {}).get("email", {})
    return {name: value for name, value in email.items() if isinstance(value, str)}


def _problem_with(settings: dict[str, str]) -> str | None:
    """What is wrong with the entries, naming fields and rules only, never their values."""
    try:
        EmailSettings.model_validate(
            {
                "from_address": "",
                "installation_name": DEFAULT_INSTALLATION_NAME,
                "resend_api_url": "https://api.resend.com",
                "request_timeout_seconds": 10,
                **settings,
                "resend_api_key": SecretStr(settings.get("resend_api_key", "")),
            }
        )
    except ValidationError as error:
        return "; ".join(
            f"{'.'.join(str(part) for part in found['loc']) or 'mail'}: {found['msg']}"
            for found in error.errors()
        )
    if any(ord(character) < 32 or ord(character) == 127 for character in "".join(settings.values())):
        return "an entry contains a control character."
    return None


def _write_settings(settings: dict[str, str]) -> None:
    """Replace the `[accounts.email]` table of the server configuration, and the matching
    lines of `compose.env` where Path B has that file; both owner-only."""
    server_file, compose_file = local_setup.SERVER_CONFIGURATION_FILE, local_setup.COMPOSE_ENVIRONMENT_FILE
    without_table = local_setup.split_email_table(server_file.read_text(encoding="utf-8"))[0]
    local_setup._write(server_file, without_table.rstrip("\n") + "\n" + _table(settings))  # noqa: SLF001
    local_setup._readable_by_owner_only(server_file)  # noqa: SLF001
    if compose_file.is_file():
        kept = [
            line
            for line in compose_file.read_text(encoding="utf-8").splitlines()
            if not line.startswith(local_setup.EMAIL_ENVIRONMENT_PREFIX)
        ]
        lines = [*kept, *_environment_lines(settings)]
        local_setup._write(compose_file, "\n".join(lines) + "\n")  # noqa: SLF001
        local_setup._readable_by_owner_only(compose_file)  # noqa: SLF001


def _table(settings: dict[str, str]) -> str:
    entries = "".join(f"{name} = {_toml_string(value)}\n" for name, value in settings.items())
    return (
        "\n# Mail of this installation. Written by `just mail-setup`; the key is a secret.\n"
        f"{local_setup.EMAIL_TABLE_HEADER}\n{entries}"
    )


def _environment_lines(settings: dict[str, str]) -> list[str]:
    prefix = local_setup.EMAIL_ENVIRONMENT_PREFIX
    return [f"{prefix}{name.upper()}={value}" for name, value in settings.items()]


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)  # A JSON string is a valid TOML basic string.


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mail_setup", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("setup", help="switch mail on (Resend), or off with --off")
    setup.add_argument("--off", action="store_true", help='switch back to sender "none"')
    setup.add_argument("--from-address", help='sender as Resend knows it, "Name <a@b.org>"')
    setup.add_argument("--installation-name", help="names the installation in the mails")
    commands.add_parser("test", help="send one test mail").add_argument("recipient")
    options = parser.parse_args(arguments)
    if options.command == "test":
        return send_test_mail(options.recipient)
    return set_up_mail(
        from_address=options.from_address,
        installation_name=options.installation_name,
        switch_off=options.off,
    )


if __name__ == "__main__":
    sys.exit(main())
