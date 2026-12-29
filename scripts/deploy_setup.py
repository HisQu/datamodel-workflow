"""A server installation's commands behind the justfile's deploy-* recipes (docs/deploy.md):
configure, check, up, setup-token, backup, restore and retain (deploy_retention.py). The
installation itself (its folder, its front and its compose command line) is
deploy_installation.py's, so every recipe runs the same files. Standard library only; it never prints a secret, except `setup-token` on request.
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
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final
from urllib.parse import urlsplit

import deploy_retention_run
import docker_labels
import pinned_versions
from compose_mongo_secrets import (
    DATABASE_NAME,
    MONGO_ROOT_USERNAME,
    MongoCredentials,
    mongo_environment,
    mongot_environment,
)
from deploy_installation import (
    BACKUP_NAME_FORMAT,
    DEFAULT_DIRECTORY,
    MONGO_ARCHIVE,
    REPOSITORY_ROOT,
    SERVER_DATA_ARCHIVE,
    Front,
    Installation,
    loopback_address_problem,
)
from local_settings import read_environment_file, write_atomically

if TYPE_CHECKING:
    from collections.abc import Sequence

SERVER_TEMPLATE: Final = REPOSITORY_ROOT / "deploy" / "dmw.toml"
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
import base64, os, shutil, sys
from pathlib import Path
from dmw.kernel.config import load_settings
from dmw.kernel.errors import DmwError
from dmw.threads.server_keys.hosts import gta_command
from dmw.data.nrese.installed import installed_nrese_problems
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
if shutil.which(gta_command(settings.threads.server_keys)[0]) is None:
    problems.append("the image carries no GTA at the server's pin (just deploy-archive adds it)")
problems += installed_nrese_problems()
for problem in problems:
    print("Inside the server container:", problem)
sys.exit(1 if problems else 0)
"""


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
    front = Front.CADDY if arguments.behind_proxy is None else Front.HOST_PROXY
    if front is Front.CADDY and not arguments.tls:
        _say("Name the ACME email address (or `internal`), or use --behind-proxy ADDRESS.")
        return 2
    if front is Front.HOST_PROXY:
        if arguments.tls:
            _say("Behind the host's proxy, that proxy ends https: give no ACME email.")
            return 2
        if problem := loopback_address_problem(arguments.behind_proxy):
            _say(f"--behind-proxy: {problem}.")
            return 2
    directory = installation.directory
    directory.mkdir(parents=True, exist_ok=True)
    _private(directory)
    for shared in ("server", "connector-releases", "project-files"):
        (directory / shared).mkdir(exist_ok=True)
        _private(directory / shared, readable_by_containers=True)
    installation.backups_directory.mkdir(exist_ok=True)
    _private(installation.backups_directory)

    front_lines = (
        f"DEPLOY_TLS={arguments.tls}\nDEPLOY_HTTP_PORT={arguments.http_port}\n"
        if front is Front.CADDY
        else f"DEPLOY_WEB_ADDRESS={arguments.behind_proxy}\n"
    )
    write_atomically(
        installation.environment_file,
        "# The compose files' variables (`just deploy-configure`). No secrets.\n"
        f"DEPLOY_NAME={arguments.name}\n"
        f"DEPLOY_DOMAIN={arguments.domain}\n"
        f"DEPLOY_FRONT={front}\n"
        f"{front_lines}"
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
    if front is Front.HOST_PROXY:
        _say(f"The host's proxy forwards {origin} to http://{arguments.behind_proxy} (D-2).")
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
    try:
        front = installation.front()
    except ValueError:
        fronts = ", ".join(Front)
        return [f"deploy.env's DEPLOY_FRONT is {variables['DEPLOY_FRONT']!r}, not one of {fronts}"]
    front_variable = "DEPLOY_TLS" if front is Front.CADDY else "DEPLOY_WEB_ADDRESS"
    problems = [
        f"deploy.env lacks {name}"
        for name in ("DEPLOY_NAME", "DEPLOY_DOMAIN", front_variable, "DEPLOY_DIRECTORY")
        if not variables.get(name)
    ]
    if problems:
        return problems
    if front is Front.HOST_PROXY and (
        problem := loopback_address_problem(variables["DEPLOY_WEB_ADDRESS"])
    ):
        problems.append(f"DEPLOY_WEB_ADDRESS: {problem}")
    # Compose prefers the shell's variables to deploy.env's, so a checked value must be the one
    # it uses. DEPLOY_DIRECTORY is a path: any spelling of the checked folder will do.
    problems += [
        f"the environment's {name} overrides deploy.env's; unset it"
        for name, value in variables.items()
        if name != "DEPLOY_DIRECTORY" and os.environ.get(name, value) != value
    ]
    # Empty counts too: Compose's `${DEPLOY_DIRECTORY:-…}` then takes the default folder.
    inherited_directory = os.environ.get("DEPLOY_DIRECTORY")
    if inherited_directory is not None and (
        not inherited_directory or Path(inherited_directory).resolve() != installation.directory
    ):
        problems.append("the environment's DEPLOY_DIRECTORY names another folder; unset it")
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
    # --remove-orphans: after a change of front, the previous one's container goes (its volumes
    # stay), so Caddy doesn't keep 80 and 443 from the host's proxy.
    return compose(installation, ["up", "--build", "--detach", "--wait", "--remove-orphans"])


def setup_token(installation: Installation) -> str:
    """The installation's first-administrator setup token; empty once the setup is closed."""
    configuration = tomllib.loads(installation.server_configuration.read_text(encoding="utf-8"))
    return str(configuration.get("accounts", {}).get("first_administrator_setup_token", ""))


def print_setup_token(installation: Installation) -> int:
    token = setup_token(installation)
    if not token:
        _say("The setup is closed: accounts.first_administrator_setup_token is empty.")
        return 1
    _say(token)
    return 0


# ---------------------------------------------------------------- backup and restore

# The Mongo image declares child volumes under /data, hiding files and obstructing deletion.
SERVER_DATA_ARCHIVE_MOUNT: Final = "/source"
# The `dmw.owner` of the one-shot containers that pack and unpack the server's files.
ARCHIVE_OWNER: Final = "deploy-backup"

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


def _archive_container(volume: str, image: str, *options: str) -> list[str]:
    """`docker run` of `image` once, with the server's files at `volume` and no network; it
    carries the deploy's owner label, or a gate run's labels when a test runs it there."""
    labels = docker_labels.label_arguments(docker_labels.owned(ARCHIVE_OWNER))
    once = ["--rm", *options, "--network", "none", *labels]
    return ["docker", "run", *once, "--volume", volume, image]


def backup(installation: Installation) -> int:
    target = installation.backups_directory / datetime.now(UTC).strftime(BACKUP_NAME_FORMAT)
    target.mkdir(parents=True)
    _private(target)
    image = pinned_versions.load().images["mongo"].reference
    if compose(installation, ["stop", *SERVICES_WITH_DATA]) != 0:
        return 1
    try:
        with (target / MONGO_ARCHIVE).open("wb") as archive:
            dump = _MONGO_TOOL.format(tool="mongodump", options=f"--db {DATABASE_NAME}")
            exec_mongo = [*installation.compose(), "exec", "-T", "mongo", "sh", "-c", dump]
            if subprocess.run(exec_mongo, stdout=archive, check=False).returncode != 0:
                return 1
        with (target / SERVER_DATA_ARCHIVE).open("wb") as archive:
            volume = f"{_server_data_volume(installation)}:{SERVER_DATA_ARCHIVE_MOUNT}:ro"
            tar = _archive_container(volume, image)
            packed = [*tar, "tar", "-C", SERVER_DATA_ARCHIVE_MOUNT, "-czf", "-", "."]
            if subprocess.run(packed, stdout=archive, check=False).returncode != 0:
                return 1
    finally:
        compose(installation, ["start", *SERVICES_WITH_DATA])
    _say(f"Backed up the database and the server's files to {target}.")
    _say("The installation folder's secrets (vault-kek above all) need their own offline copy.")
    return 0


def restore(installation: Installation, source: Path) -> int:
    archives = (source / MONGO_ARCHIVE, source / SERVER_DATA_ARCHIVE)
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
            volume = f"{_server_data_volume(installation)}:{SERVER_DATA_ARCHIVE_MOUNT}"
            untar = (
                f"find {SERVER_DATA_ARCHIVE_MOUNT} -mindepth 1 -delete"
                f" && tar -C {SERVER_DATA_ARCHIVE_MOUNT} -xzf -"
            )
            unpacked = [*_archive_container(volume, image, "-i"), "sh", "-c", untar]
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
        case "retain":
            return deploy_retention_run.command(installation, REPOSITORY_ROOT, arguments, _say)
    return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--directory", help="the installation's folder (default: .local/deploy)")
    commands = parser.add_subparsers(dest="command", required=True)
    configure_command = commands.add_parser("configure", help="write the installation's folder")
    configure_command.add_argument("domain", help="the public host name, such as dmw.example.org")
    configure_command.add_argument(
        "tls",
        nargs="?",
        help="Caddy's front: the ACME account's email address, or `internal` for its own CA",
    )
    configure_command.add_argument(
        "--behind-proxy",
        metavar="ADDRESS",
        help="no Caddy: the host's own proxy ends https and forwards to `web` at this loopback "
        "address, such as 127.0.0.1:3012",
    )
    configure_command.add_argument("--name", default="dmw", help="the compose project's name")
    configure_command.add_argument("--http-port", type=int, default=80, help="Caddy's http port")
    configure_command.add_argument(
        "--https-port", type=int, default=443, help="the public https port (the origin's)"
    )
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
    retain_command = commands.add_parser(
        "retain", help="list the backups, code folders and archives retention.toml lets go"
    )
    deploy_retention_run.add_arguments(retain_command)
    return parser


if __name__ == "__main__":
    sys.exit(main())
