"""A server installation's helpers behind the justfile's deploy-* recipes (docs/deploy.md).

The installation's folder (DEPLOY_DIRECTORY, default .local/deploy, which Git ignores) holds
everything that is not in the repository:

    deploy.env              compose.production.yml's variables; no secrets
    mongo.env, mongot.env   MongoDB's users and the replica set's key (compose.yaml's format)
    server/                 mounted read-only into the server container at /run/secrets/dmw:
      dmw.toml              the server's configuration (from deploy/dmw.toml)
      vault-kek             the vault's key-encryption key
      github-app.pem, github-client-secret   optional: the GitHub App's files
    connector-releases/     the connector releases the server offers
    project-files/          files a project's settings name
    backups/                what `backup` writes

This script owns the compose command line of the installation, so every recipe runs the same
files. Standard library only; it never prints a secret, except `setup-token` on request.
"""

from __future__ import annotations

import argparse
import base64
import os
import platform
import secrets
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

import pinned_versions
from compose_mongo_secrets import (
    DATABASE_NAME,
    MONGO_ROOT_USERNAME,
    MongoCredentials,
    mongo_environment,
    mongot_environment,
)
from local_settings import read_environment_file, write_atomically

if TYPE_CHECKING:
    from collections.abc import Sequence

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
DEFAULT_DIRECTORY: Final = REPOSITORY_ROOT / ".local" / "deploy"
SERVER_TEMPLATE: Final = REPOSITORY_ROOT / "deploy" / "dmw.toml"
COMPOSE_FILES: Final = ("compose.yaml", "compose.production.yml")
CONTAINER_SECRETS: Final = "/run/secrets/dmw/"
"""Where the server container sees the installation's server/ folder."""
CONTAINER_RELEASES: Final = "/srv/dmw/connector-releases"
SETUP_TOKEN_BYTES: Final = 32
SETUP_TOKEN_MINIMUM_LENGTH: Final = 32
KEK_BYTES: Final = 32
SERVICES_WITH_DATA: Final = ("server",)
"""Stopped during a backup or restore, so MongoDB and the server's files stay one state."""

# Run inside the built server image by `check`, as the server's own user with its real mounts:
# the server's own loader validates every setting, then each file it names must be readable.
CONTAINER_CHECK: Final = """\
import base64, os, sys
from pathlib import Path
from dmw.kernel.config import load_settings
from dmw.kernel.errors import DmwError
try:
    configuration_file = Path(os.environ["DMW_LOCAL_CONFIGURATION_FILE"])
    settings = load_settings(local_configuration_file=configuration_file)
except DmwError as error:
    print("The server refuses its configuration:", error.message, dict(error.details))
    sys.exit(2)
problems = []
kek = settings.vault.key_encryption_key_file
try:
    if len(base64.b64decode(Path(kek).read_bytes().strip(), validate=True)) != 32:
        problems.append(f"{kek} does not hold 32 bytes in base64")
except Exception as error:
    problems.append(f"{kek} cannot be read: {type(error).__name__}")
github = settings.accounts.external_connections.github
for path in (github.private_key_file, github.client_secret_file) if github.configured else ():
    if not os.access(path, os.R_OK):
        problems.append(f"{path} cannot be read")
if not (settings.server.dmw_library_seed_directory / "seed.json").is_file():
    problems.append("the image carries no DMW library (server.dmw_library_seed_directory)")
for problem in problems:
    print("Inside the server container:", problem)
sys.exit(1 if problems else 0)
"""


@dataclass(frozen=True)
class Installation:
    directory: Path

    @property
    def environment_file(self) -> Path:
        return self.directory / "deploy.env"

    @property
    def server_directory(self) -> Path:
        return self.directory / "server"

    @property
    def server_configuration(self) -> Path:
        return self.server_directory / "dmw.toml"

    @property
    def mongo_environment(self) -> Path:
        return self.directory / "mongo.env"

    @property
    def mongot_environment(self) -> Path:
        return self.directory / "mongot.env"

    def variables(self) -> dict[str, str]:
        return read_environment_file(self.environment_file)

    def compose(self) -> list[str]:
        command = ["docker", "compose", "--env-file", str(self.environment_file)]
        for name in COMPOSE_FILES:
            command += ["--file", str(REPOSITORY_ROOT / name)]
        return command

    def origin(self) -> str:
        variables = self.variables()
        port = variables.get("DEPLOY_HTTPS_PORT", "443")
        return f"https://{variables['DEPLOY_DOMAIN']}" + ("" if port == "443" else f":{port}")


def _say(text: str) -> None:
    print(text, flush=True)


def _private(path: Path, *, readable_by_containers: bool = False) -> None:
    """Owner-only on the host. The server container runs as its own user, so what it reads is
    readable inside the owner-only installation folder (Windows keeps a profile private)."""
    if platform.system() == "Windows":
        return
    if path.is_dir():
        path.chmod(0o755 if readable_by_containers else 0o700)
    else:
        path.chmod(0o644 if readable_by_containers else 0o600)


# ---------------------------------------------------------------- configure


def configure(installation: Installation, arguments: argparse.Namespace) -> int:
    directory = installation.directory
    directory.mkdir(parents=True, exist_ok=True)
    _private(directory)
    for shared in ("server", "connector-releases", "project-files"):
        (directory / shared).mkdir(exist_ok=True)
        _private(directory / shared, readable_by_containers=True)
    (directory / "backups").mkdir(exist_ok=True)
    _private(directory / "backups")

    write_atomically(
        installation.environment_file,
        "# compose.production.yml's variables (`just deploy-configure`). No secrets.\n"
        f"DEPLOY_NAME={arguments.name}\n"
        f"DEPLOY_DOMAIN={arguments.domain}\n"
        f"DEPLOY_TLS={arguments.tls}\n"
        f"DEPLOY_HTTP_PORT={arguments.http_port}\n"
        f"DEPLOY_HTTPS_PORT={arguments.https_port}\n"
        f"DEPLOY_DIRECTORY={directory.resolve().as_posix()}\n",
    )
    credentials = MongoCredentials.kept_or_generated(
        read_environment_file(installation.mongo_environment)
    )
    write_atomically(installation.mongo_environment, mongo_environment(credentials))
    write_atomically(installation.mongot_environment, mongot_environment(credentials))
    for secret in (installation.mongo_environment, installation.mongot_environment):
        _private(secret)

    kek = installation.server_directory / "vault-kek"
    if not kek.is_file():
        write_atomically(kek, base64.b64encode(secrets.token_bytes(KEK_BYTES)).decode() + "\n")
    _private(kek, readable_by_containers=True)

    origin = installation.origin()
    if installation.server_configuration.is_file():
        _say(f"Kept {installation.server_configuration} as it is; edit it there.")
    else:
        text = SERVER_TEMPLATE.read_text(encoding="utf-8")
        for placeholder, value in {
            "{mongo_url}": credentials.dmw_connection_url("mongo:27017"),
            "{setup_token}": secrets.token_urlsafe(SETUP_TOKEN_BYTES),
            "{origin}": origin,
        }.items():
            text = text.replace(placeholder, value)
        write_atomically(installation.server_configuration, text)
    _private(installation.server_configuration, readable_by_containers=True)

    _say(f"Wrote the installation in {directory} (secrets not shown).")
    _say(f"The public origin: {origin}")
    _say("Next: `just deploy-check`, then `just deploy-up`. Back up the folder offline.")
    return 0


# ---------------------------------------------------------------- check


def check(installation: Installation, *, in_container: bool) -> int:
    problems = _host_problems(installation)
    for problem in problems:
        _say(f"Problem: {problem}")
    if problems:
        return 1
    compose = installation.compose()
    if subprocess.run([*compose, "config", "--quiet"], check=False).returncode != 0:
        return 1
    if in_container:
        if subprocess.run([*compose, "build", "server"], check=False).returncode != 0:
            return 1
        run = [*compose, "run", "--rm", "--no-deps", "-T", "--entrypoint", "python", "server"]
        if subprocess.run([*run, "-c", CONTAINER_CHECK], check=False).returncode != 0:
            return 1
    _say(f"The installation's configuration holds for {installation.origin()}.")
    return 0


def _host_problems(installation: Installation) -> list[str]:  # noqa: PLR0912 - one list of checks
    for required in (
        installation.environment_file,
        installation.mongo_environment,
        installation.mongot_environment,
        installation.server_configuration,
    ):
        if not required.is_file():
            return [f"{required} is missing: run `just deploy-configure` first"]
    variables = installation.variables()
    problems = [
        f"deploy.env lacks {name}"
        for name in ("DEPLOY_NAME", "DEPLOY_DOMAIN", "DEPLOY_TLS", "DEPLOY_DIRECTORY")
        if not variables.get(name)
    ]
    if problems:
        return problems
    if Path(variables["DEPLOY_DIRECTORY"]).resolve() != installation.directory.resolve():
        problems.append("deploy.env's DEPLOY_DIRECTORY names another folder")
    origin = installation.origin()
    configuration = tomllib.loads(installation.server_configuration.read_text(encoding="utf-8"))

    def setting(*path: str) -> object:
        value: object = configuration
        for key in path:
            value = value.get(key) if isinstance(value, dict) else None
        return value

    if setting("threads", "connector_hub", "public_origin") != origin:
        problems.append(f"threads.connector_hub.public_origin is not {origin} (deploy.env)")
    if urlsplit(origin).scheme != "https":
        problems.append("the public origin must be https")
    if setting("data", "identifiers", "iri_base") != f"{origin}/id":
        problems.append(f"data.identifiers.iri_base is not {origin}/id (nginx serves /id/)")
    if setting("accounts", "session_cookie", "secure") is False:
        problems.append("accounts.session_cookie.secure is false: browsers would send it in clear")
    if setting("server", "api_documentation") is True:
        problems.append("server.api_documentation is on: a hosted DMW does not publish it")
    if setting("threads", "connector_hub", "release_folder") != CONTAINER_RELEASES:
        problems.append(f"threads.connector_hub.release_folder is not {CONTAINER_RELEASES}")
    token = setting("accounts", "first_administrator_setup_token")
    if not isinstance(token, str) or 0 < len(token) < SETUP_TOKEN_MINIMUM_LENGTH:
        problems.append("accounts.first_administrator_setup_token is neither empty nor long enough")
    mongo_url = setting("mongo", "connection_url")
    credentials = MongoCredentials.kept_or_generated(
        read_environment_file(installation.mongo_environment)
    )
    if mongo_url != credentials.dmw_connection_url("mongo:27017"):
        problems.append("mongo.connection_url is not DMW's user of mongo.env")
    for name, file in _named_secret_files(configuration):
        host_file = installation.server_directory / file.removeprefix(CONTAINER_SECRETS)
        if not file.startswith(CONTAINER_SECRETS):
            problems.append(f"{name} must name a file in {CONTAINER_SECRETS} (the server/ folder)")
        elif not host_file.is_file():
            problems.append(f"{name} names {file}, but {host_file} is missing")
    return problems


def _named_secret_files(configuration: dict[str, object]) -> list[tuple[str, str]]:
    vault = configuration.get("vault")
    accounts = configuration.get("accounts")
    connections = accounts.get("external_connections") if isinstance(accounts, dict) else None
    github = connections.get("github") if isinstance(connections, dict) else None
    kek = vault.get("key_encryption_key_file") if isinstance(vault, dict) else None
    named = [("vault.key_encryption_key_file", kek)]
    if isinstance(github, dict):
        prefix = "accounts.external_connections.github."
        keys = ("private_key_file", "client_secret_file")
        named += [(prefix + key, github.get(key)) for key in keys]
    return [(name, file) for name, file in named if isinstance(file, str) and file]


# ---------------------------------------------------------------- run


def compose(installation: Installation, arguments: Sequence[str]) -> int:
    return subprocess.run([*installation.compose(), *arguments], check=False).returncode


def up(installation: Installation) -> int:
    if check(installation, in_container=False) != 0:
        return 1
    return compose(installation, ["up", "--build", "--detach", "--wait"])


def print_setup_token(installation: Installation) -> int:
    configuration = tomllib.loads(installation.server_configuration.read_text(encoding="utf-8"))
    token = configuration.get("accounts", {}).get("first_administrator_setup_token", "")
    if not token:
        _say("The setup is closed: accounts.first_administrator_setup_token is empty.")
        return 1
    _say(token)
    return 0


# ---------------------------------------------------------------- backup and restore

# mongodump and mongorestore read the root password from a file in mongo's owner-only tmpfs
# (compose.yaml), never from their command line.
_MONGO_TOOL: Final = (
    "umask 077"
    " && printf 'password: %s\\n' \"$(cat /run/mongo/root-password)\" > /run/mongo/tool.yaml"
    " && {tool} --config /run/mongo/tool.yaml --username "
    + MONGO_ROOT_USERNAME
    + " --authenticationDatabase admin --archive --gzip --quiet {options}"
    "; status=$?; rm -f /run/mongo/tool.yaml; exit $status"
)
# Before a restore: the DMW database goes whole, so a collection made after the backup does
# not survive it (mongorestore --drop drops only the collections the archive holds). Users
# live in admin and stay.
_DROP_DATABASE: Final = (
    "mongosh mongodb://localhost:27017/admin --quiet --eval '"
    f'db.auth("{MONGO_ROOT_USERNAME}",'
    ' require("fs").readFileSync("/run/mongo/root-password", "utf8").trim());'
    f' db.getSiblingDB("{DATABASE_NAME}").dropDatabase()'
    "'"
)


def _server_data_volume(installation: Installation) -> str:
    return f"{installation.variables()['DEPLOY_NAME']}_server-data"


def backup(installation: Installation) -> int:
    target = installation.directory / "backups" / datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target.mkdir(parents=True)
    _private(target)
    image = pinned_versions.load().images["mongo"].reference
    if compose(installation, ["stop", *SERVICES_WITH_DATA]) != 0:
        return 1
    try:
        with (target / "mongo.archive.gz").open("wb") as archive:
            dump = _MONGO_TOOL.format(tool="mongodump", options=f"--db {DATABASE_NAME}")
            exec_mongo = [*installation.compose(), "exec", "-T", "mongo", "sh", "-c", dump]
            if subprocess.run(exec_mongo, stdout=archive, check=False).returncode != 0:
                return 1
        with (target / "server-data.tar.gz").open("wb") as archive:
            volume = f"{_server_data_volume(installation)}:/data:ro"
            tar = ["docker", "run", "--rm", "--network", "none", "--volume", volume, image]
            packed = [*tar, "tar", "-C", "/data", "-czf", "-", "."]
            if subprocess.run(packed, stdout=archive, check=False).returncode != 0:
                return 1
    finally:
        compose(installation, ["start", *SERVICES_WITH_DATA])
    _say(f"Backed up the database and the server's files to {target}.")
    _say("The installation folder's secrets (vault-kek above all) need their own offline copy.")
    return 0


def restore(installation: Installation, source: Path) -> int:
    archives = (source / "mongo.archive.gz", source / "server-data.tar.gz")
    if not all(archive.is_file() for archive in archives):
        _say(f"{source} is not a folder `just deploy-backup` wrote.")
        return 1
    image = pinned_versions.load().images["mongo"].reference
    if compose(installation, ["stop", *SERVICES_WITH_DATA]) != 0:
        return 1
    try:
        exec_mongo = [*installation.compose(), "exec", "-T", "mongo", "sh", "-c"]
        if subprocess.run([*exec_mongo, _DROP_DATABASE], check=False).returncode != 0:
            return 1
        with archives[0].open("rb") as archive:
            load = _MONGO_TOOL.format(tool="mongorestore", options="--drop")
            if subprocess.run([*exec_mongo, load], stdin=archive, check=False).returncode != 0:
                return 1
        with archives[1].open("rb") as archive:
            volume = f"{_server_data_volume(installation)}:/data"
            untar = "find /data -mindepth 1 -delete && tar -C /data -xzf -"
            tar = ["docker", "run", "--rm", "-i", "--network", "none", "--volume", volume, image]
            unpacked = [*tar, "sh", "-c", untar]
            if subprocess.run(unpacked, stdin=archive, check=False).returncode != 0:
                return 1
    finally:
        compose(installation, ["start", *SERVICES_WITH_DATA])
    _say(f"Restored the database and the server's files from {source}.")
    return 0


# ---------------------------------------------------------------- command line


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    named = arguments.directory or os.environ.get("DEPLOY_DIRECTORY")
    directory = Path(named) if named else DEFAULT_DIRECTORY
    installation = Installation(directory.resolve())
    match arguments.command:
        case "configure":
            return configure(installation, arguments)
        case "check":
            return check(installation, in_container=not arguments.host_only)
        case "up":
            return up(installation)
        case "compose":
            return compose(installation, arguments.compose_arguments)
        case "setup-token":
            return print_setup_token(installation)
        case "backup":
            return backup(installation)
        case "restore":
            return restore(installation, Path(arguments.source))
    return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--directory", help="the installation's folder (default: .local/deploy)")
    commands = parser.add_subparsers(dest="command", required=True)
    configure_command = commands.add_parser("configure", help="write the installation's folder")
    configure_command.add_argument("domain", help="the public host name, such as dmw.example.org")
    configure_command.add_argument(
        "tls", help="the ACME account's email address, or `internal` for Caddy's own CA"
    )
    configure_command.add_argument("--name", default="dmw", help="the compose project's name")
    configure_command.add_argument("--http-port", type=int, default=80)
    configure_command.add_argument("--https-port", type=int, default=443)
    check_command = commands.add_parser("check", help="check the installation without starting it")
    check_command.add_argument(
        "--host-only", action="store_true", help="skip building the server image to check inside it"
    )
    commands.add_parser("up", help="check, build and start the installation")
    compose_command = commands.add_parser("compose", help="run docker compose on the installation")
    compose_command.add_argument("compose_arguments", nargs=argparse.REMAINDER)
    commands.add_parser("setup-token", help="print the first administrator's setup token")
    commands.add_parser("backup", help="back up the database and the server's files")
    restore_command = commands.add_parser("restore", help="restore what `backup` wrote")
    restore_command.add_argument("source", help="the backup's folder")
    return parser


if __name__ == "__main__":
    sys.exit(main())
