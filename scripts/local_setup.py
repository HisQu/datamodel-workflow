"""Local setup helpers behind the root justfile (README.md, "Set up").

Run them through `just`, for example `just configure-local`. Standard library only, except
`reset-local-data`, which drops the database with the server's pymongo (the justfile runs
it in the server's environment).

Everything this writes lives in `.local/dmw/`, which Git ignores. Fictional or generated
values only; the setup token and the MongoDB passwords are made here and never committed.
The passwords are never printed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal

import pinned_versions
from compose_mongo_secrets import (
    DATABASE_NAME,
    MongoCredentials,
    mongo_environment,
    mongot_environment,
)
from local_mongo import DEFAULT_MONGO_PORT, port_answers, start_database, stop_database
from local_settings import SettingsContainerRecord, read_environment_file, write_atomically
from mongo_search import loopback_url

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

type RunMode = Literal["native", "docker"]

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
LOCAL_DIRECTORY: Final = REPOSITORY_ROOT / ".local" / "dmw"
SERVER_CONFIGURATION_FILE: Final = LOCAL_DIRECTORY / "dmw.local.toml"
CONNECTOR_CONFIGURATION_FILE: Final = LOCAL_DIRECTORY / "connector.toml"
COMPOSE_ENVIRONMENT_FILE: Final = LOCAL_DIRECTORY / "compose.env"
MONGO_ENVIRONMENT_FILE: Final = LOCAL_DIRECTORY / "mongo.env"
"""The compose MongoDB's root user, DMW's own user (compose.yaml, security review H-3), mongot's
user and the replica set's key."""
MONGOT_ENVIRONMENT_FILE: Final = LOCAL_DIRECTORY / "mongot.env"
"""The compose mongot's password, and nothing else of MongoDB's."""
JUST_SETTINGS_FILE: Final = LOCAL_DIRECTORY / "settings.env"
DATA_DIRECTORY: Final = LOCAL_DIRECTORY / "data"
CONNECTOR_DATA_DIRECTORY: Final = LOCAL_DIRECTORY / "connector-data"
WORKSPACE_DIRECTORY: Final = LOCAL_DIRECTORY / "workspace"
"""The workspace the connector's profile `annual-reports` opens to reviewed tools."""
WHEELS_DIRECTORY: Final = LOCAL_DIRECTORY / "wheels"
"""First-party wheels the connector's Python tool runtime may install, such as the converter."""
CONNECTOR_TEMPLATE_FILE: Final = REPOSITORY_ROOT / "scripts" / "templates" / "connector.local.toml"
SERVER_TEMPLATE_FILE: Final = REPOSITORY_ROOT / "scripts" / "templates" / "server.toml"
RESEARCHSPACE_TOOL_DIRECTORY: Final = REPOSITORY_ROOT / "tools" / "researchspace-config"
ORIGIN_PLACEHOLDER: Final = "{origin}"
CONNECTOR_CONFIGURATION_SCHEMA: Final = (
    REPOSITORY_ROOT / "connector" / "schema" / "connector-config.schema.json"
)
GTA_REQUIREMENT_PLACEHOLDER: Final = "{gta_requirement}"
WORKSPACE_PLACEHOLDER: Final = "{workspace_directory}"
WHEELS_PLACEHOLDER: Final = "{wheels_directory}"
EMAIL_TABLE_HEADER: Final = "[accounts.email]"
EMAIL_ENVIRONMENT_PREFIX: Final = "DMW_ACCOUNTS__EMAIL__"
"""What `just mail-setup` writes (scripts/mail_setup.py); `configure-local` keeps it."""

DOCKER_WEB_PORT: Final = 8080
SETUP_TOKEN_BYTES: Final = 32


def _say(text: str) -> None:
    sys.stdout.write(f"{text}\n")


# ---------------------------------------------------------------- check-prerequisites


@dataclass(frozen=True)
class Prerequisite:
    name: str
    command: Sequence[str]
    needed_for: frozenset[RunMode]


PREREQUISITES: Final = (
    Prerequisite("Git", ("git", "--version"), frozenset({"native", "docker"})),
    Prerequisite("uv", ("uv", "--version"), frozenset({"native", "docker"})),
    Prerequisite("Node.js", ("node", "--version"), frozenset({"native", "docker"})),
    Prerequisite("npm", ("npm", "--version"), frozenset({"native", "docker"})),
    Prerequisite("just", ("just", "--version"), frozenset({"native", "docker"})),
    Prerequisite("Docker", ("docker", "--version"), frozenset({"docker"})),
)


def check_prerequisites(mode: RunMode, mongo_port: int) -> int:
    missing: list[str] = []
    for prerequisite in PREREQUISITES:
        version = _version_of(prerequisite.command)
        needed = mode in prerequisite.needed_for
        problem = _version_problem(prerequisite, version)
        status = "ok" if problem is None else problem
        if problem is not None and needed:
            missing.append(prerequisite.name)
        elif problem is not None:
            status += " (optional on this path)"
        _say(f"  {prerequisite.name:<12} {version or '-':<40} {status}")
    _say(f"  {'GTA access':<12} {gta_repository():<40} {_gta_access()}")
    if mode == "native":
        mongo_status = _mongo_status(mongo_port)
        _say(f"  {'MongoDB':<12} {'127.0.0.1:' + str(mongo_port):<40} {mongo_status}")
        if mongo_status == "missing":
            missing.append("MongoDB")
    if missing:
        _say(f"\nMissing: {', '.join(missing)}. See README.md, 'Set up', step 1.")
        return 1
    _say("\nEverything needed is installed.")
    return 0


def _gta_access() -> str:
    """Whether Git reaches the private GTA repository over SSH. API-key routes need it to
    install GTA (ADR-0020); agents and everything else work without it."""
    git = shutil.which("git")
    if git is None:
        return "unknown (no Git)"
    try:
        completed = subprocess.run(  # noqa: S603 - fixed command, no user input
            [git, "ls-remote", gta_repository(), "HEAD"],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "not reachable (optional: needed for API-key routes)"
    if completed.returncode != 0:
        return "no SSH access (optional: needed for API-key routes)"
    return "ok"


def _version_of(command: Sequence[str]) -> str | None:
    executable = shutil.which(command[0])
    if executable is None:
        return None
    try:
        completed = subprocess.run(  # noqa: S603 - fixed commands, no user input
            [executable, *command[1:]], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    output = (completed.stdout or completed.stderr).strip().splitlines()
    return output[0] if completed.returncode == 0 and output else None


def _version_problem(prerequisite: Prerequisite, version: str | None) -> str | None:
    if version is None:
        return "missing"
    if prerequisite.command[0] == "node":
        major, minimum = re.match(r"v(\d+)", version), pinned_versions.load().node_major
        if major is None or int(major.group(1)) < minimum:
            return f"too old: Node {minimum} or newer is needed"
    return None


def _mongo_status(port: int) -> str:
    if port_answers(port):
        return "ok (answers)"
    if shutil.which("docker") is not None:
        return "not running; `just db-start` starts it in a container"
    return "missing"


# ---------------------------------------------------------------- configure-local


@dataclass(frozen=True)
class LocalPorts:
    web: int
    server: int
    mongo: int
    docker_web: int = DOCKER_WEB_PORT
    """Path B's one published port (compose.yaml reads it from settings.env)."""


def configure_local(mode: RunMode, ports: LocalPorts, claude_config_dir: str | None = None) -> int:
    for directory in (LOCAL_DIRECTORY, WORKSPACE_DIRECTORY, WHEELS_DIRECTORY):
        directory.mkdir(parents=True, exist_ok=True)
    setup_token = _existing_setup_token() or secrets.token_urlsafe(SETUP_TOKEN_BYTES)
    credentials = MongoCredentials.kept_or_generated(read_environment_file(MONGO_ENVIRONMENT_FILE))
    origin = _app_origin(mode, ports)
    mail_table = split_email_table(_read_text(SERVER_CONFIGURATION_FILE))[1]
    mail_lines = email_environment_lines(_read_text(COMPOSE_ENVIRONMENT_FILE))
    _write(
        SERVER_CONFIGURATION_FILE,
        _server_configuration(ports, setup_token, _existing_credentialed_mongo_url()) + mail_table,
    )
    _write(
        COMPOSE_ENVIRONMENT_FILE,
        _compose_environment(setup_token, origin, credentials) + "".join(mail_lines),
    )
    _write(MONGO_ENVIRONMENT_FILE, mongo_environment(credentials))
    _write(MONGOT_ENVIRONMENT_FILE, mongot_environment(credentials))
    if claude_config_dir is None and CONNECTOR_CONFIGURATION_FILE.is_file():
        existing = tomllib.loads(CONNECTOR_CONFIGURATION_FILE.read_text(encoding="utf-8"))
        claude_config_dir = (
            existing.get("agents", {})
            .get("claude-code", {})
            .get("env", {})
            .get("CLAUDE_CONFIG_DIR")
        )
    _write(CONNECTOR_CONFIGURATION_FILE, connector_configuration(origin, claude_config_dir))
    container_record = SettingsContainerRecord(JUST_SETTINGS_FILE).lines()
    _write(JUST_SETTINGS_FILE, _just_settings(mode, ports, origin) + container_record)
    secrets_written = (
        SERVER_CONFIGURATION_FILE,
        COMPOSE_ENVIRONMENT_FILE,
        MONGO_ENVIRONMENT_FILE,
        MONGOT_ENVIRONMENT_FILE,
    )
    for secret in secrets_written:
        _readable_by_owner_only(secret)
    _say(f"Wrote the local configuration for the {mode} path to {LOCAL_DIRECTORY}:")
    for written in (*secrets_written, CONNECTOR_CONFIGURATION_FILE, JUST_SETTINGS_FILE):
        _say(f"  {written.name}")
    _say("MongoDB's secrets for Path B are in mongo.env, mongot.env and compose.env (not shown).")
    _say(f"\nMail: {_mail_status(mail_table)}. Optional: `just mail-setup` sends mail through Resend.")
    _say(f"\nThe app's address: {origin}")
    # Secrets go into the files only: this output ends up in logs (Johannes, 28 Oct).
    _say(
        f"The first administrator's setup token is in {SERVER_CONFIGURATION_FILE.name} "
        "(not shown; `just setup-token` shows it)."
    )
    return 0


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def split_email_table(text: str) -> tuple[str, str]:
    """The server configuration without its `[accounts.email]` table, and that table (with
    its comments, ending in a newline; empty if there is none)."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if line.strip() == EMAIL_TABLE_HEADER), None)
    if start is None:
        return text, ""
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("[")), len(lines))
    return "".join(lines[:start] + lines[end:]), "\n" + "".join(lines[start:end]).rstrip() + "\n"


def email_environment_lines(text: str) -> list[str]:
    """The `DMW_ACCOUNTS__EMAIL__*` lines of a compose environment file."""
    return [
        line + "\n" for line in text.splitlines() if line.startswith(EMAIL_ENVIRONMENT_PREFIX)
    ]


def _mail_status(mail_table: str) -> str:
    sender = tomllib.loads(mail_table).get("accounts", {}).get("email", {}).get("sender", "none")
    return f"sender {sender}"


def _app_origin(mode: RunMode, ports: LocalPorts) -> str:
    web_port = ports.docker_web if mode == "docker" else ports.web
    return f"http://127.0.0.1:{web_port}"


def _existing_setup_token() -> str | None:
    if not SERVER_CONFIGURATION_FILE.is_file():
        return None
    configuration = tomllib.loads(SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    accounts = configuration.get("accounts", {})
    token = accounts.get("first_administrator_setup_token") if isinstance(accounts, dict) else None
    return token if isinstance(token, str) and token else None


def _configured_mongo_url() -> str | None:
    """Path A's `connection_url` in the written server configuration."""
    if not SERVER_CONFIGURATION_FILE.is_file():
        return None
    configuration = tomllib.loads(SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    mongo = configuration.get("mongo", {})
    url = mongo.get("connection_url") if isinstance(mongo, dict) else None
    return url if isinstance(url, str) else None


def _existing_credentialed_mongo_url() -> str | None:
    """Path A's `connection_url`, if someone gave it a user (README.md, MongoDB with a
    login); it is kept as it is."""
    url = _configured_mongo_url()
    return url if url is not None and "@" in url else None


def _warn_about_a_url_without_direct_connection() -> None:
    """A configuration written before MongoDB Search lacks directConnection=true, without which
    the server looks for the replica-set member by its network name, `mongo`, and fails."""
    url = _configured_mongo_url()
    if url is not None and "127.0.0.1" in url and "directConnection=true" not in url:
        _say(
            f"{SERVER_CONFIGURATION_FILE.name} connects to MongoDB without directConnection=true. "
            "Run `just configure-local` once more (it keeps the setup token and a URL with a "
            "user; add `?directConnection=true` to such a URL yourself)."
        )


def _server_configuration(
    ports: LocalPorts, setup_token: str, credentialed_mongo_url: str | None = None
) -> str:
    origin = f"http://127.0.0.1:{ports.web}"
    replacements = {
        "{server_port}": str(ports.server),
        "{mongo_url}": credentialed_mongo_url or loopback_url(f"127.0.0.1:{ports.mongo}"),
        "{database_name}": DATABASE_NAME,
        "{setup_token}": setup_token,
        "{session_cookie_name}": _session_cookie_name(origin),
        "{data_directory}": DATA_DIRECTORY.as_posix(),
        ORIGIN_PLACEHOLDER: origin,
    }
    return _filled(SERVER_TEMPLATE_FILE, replacements) + _researchspace_table()


def _researchspace_table() -> str:
    """This checkout's ResearchSpace configuration tool (knowledge-data.md K-13): the
    platform ships none, so a checkout without it gets no ResearchSpace."""
    if not RESEARCHSPACE_TOOL_DIRECTORY.is_dir():
        return ""
    tool = RESEARCHSPACE_TOOL_DIRECTORY.as_posix()
    command = json.dumps(["uv", "run", "--no-sync", "--directory", tool, "python", "-m"])
    return f"\n[data.researchspace]\ntool_command = {command}\n"


def _filled(template: Path, replacements: dict[str, str]) -> str:
    text = template.read_text(encoding="utf-8")
    for placeholder, value in replacements.items():
        text = text.replace(placeholder, value)
    return text


def _session_cookie_name(origin: str) -> str:
    # Cookies share a host across ports; keep each app origin's session separate.
    digest = hashlib.sha256(origin.encode("utf-8")).hexdigest()[:12]
    return f"dmw_session_{digest}"


def _compose_environment(setup_token: str, origin: str, credentials: MongoCredentials) -> str:
    return f"""\
# Read by compose.yaml for the server container (README.md, Path B).
# Written by `just configure-local`. Git ignores this folder. Secret: never share it.
DMW_MONGO__CONNECTION_URL={credentials.dmw_connection_url("mongo:27017")}
# The interactive API docs at /api/docs, for local use only; remove where DMW is hosted.
DMW_SERVER__API_DOCUMENTATION=true
DMW_ACCOUNTS__FIRST_ADMINISTRATOR_SETUP_TOKEN={setup_token}
DMW_ACCOUNTS__SESSION_COOKIE__NAME={_session_cookie_name(origin)}
"""


def connector_configuration(origin: str, claude_config_dir: str | None = None) -> str:
    """The connector's settings with every agent and API route in scope (ADR-0019), none
    commented out; keys are named, never written (connector.md CN-3, CN-9). The workspace
    and wheel folders are this checkout's, so MVP 2 needs no manual edit."""
    replacements = {
        ORIGIN_PLACEHOLDER: origin,
        GTA_REQUIREMENT_PLACEHOLDER: gta_requirement(),
        WORKSPACE_PLACEHOLDER: WORKSPACE_DIRECTORY.as_posix(),
        WHEELS_PLACEHOLDER: WHEELS_DIRECTORY.as_posix(),
    }
    text = _filled(CONNECTOR_TEMPLATE_FILE, replacements)
    if claude_config_dir is not None:
        # An explicit existing login folder opts out of the dedicated default.
        text = text.replace(
            '[agents.claude-code]\nadapter = "@agentclientprotocol/claude-agent-acp"\n'
            'profile = "dedicated"',
            '[agents.claude-code]\nadapter = "@agentclientprotocol/claude-agent-acp"\n'
            'profile = "user"',
        )
        text = text.replace(
            "[agents.claude-code]",
            "[agents.claude-code]\nenv = { CLAUDE_CONFIG_DIR = "
            + json.dumps(claude_config_dir)
            + " }",
        )
    return text


def gta_requirement() -> str:
    """The pinned GTA, read from the connector configuration's defaults, the one place
    that names its commit (ADR-0020)."""
    schema = json.loads(CONNECTOR_CONFIGURATION_SCHEMA.read_text(encoding="utf-8"))
    requirement: str = schema["$defs"]["GtaConfiguration"]["properties"]["requirement"]["default"]
    return requirement


def prepare_rg_workspace() -> int:
    """Stage the packaged public taxonomy where RG's reviewed matcher expects it."""
    artifacts = REPOSITORY_ROOT / "server" / "seed" / "rg" / "rg-derived" / "items" / "artifacts"
    reference = json.loads((artifacts / "reference-vocabularies.json").read_text(encoding="utf-8"))[
        "content"
    ]["vocabularies"][0]
    source = (artifacts / "historians-taxonomy.md").read_text(encoding="utf-8")
    _, opening, body = source.partition("````turtle\n")
    taxonomy, closing, _ = body.rpartition("\n````")
    if (
        not opening
        or not closing
        or hashlib.sha256(taxonomy.encode()).hexdigest() != reference["sha256"]
    ):
        _say("Packaged RG taxonomy does not match its pinned reference digest; nothing written.")
        return 1
    target = (WORKSPACE_DIRECTORY / reference["path"]).resolve()
    if not target.is_relative_to(WORKSPACE_DIRECTORY.resolve()):
        _say("RG reference path must stay inside the local workspace; nothing written.")
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    _write(target, taxonomy)
    _say(f"Prepared RG reference vocabulary: {target}")
    return 0


def gta_repository() -> str:
    """The SSH address of the pinned requirement's repository, for `git ls-remote`:
    `… @ git+ssh://git@github.com/HisQu/GTA.git@<commit>` gives `git@github.com:HisQu/GTA.git`."""
    url = gta_requirement().split(" @ git+ssh://", 1)[1].rsplit("@", 1)[0]
    host, _, path = url.partition("/")
    return f"{host}:{path}"


def _just_settings(mode: RunMode, ports: LocalPorts, origin: str) -> str:
    # Both paths' ports are kept, for switching between them; `just up` hands
    # LOCAL_DOCKER_WEB_PORT to compose.yaml.
    return f"""\
# Read by the justfile. Written by `just configure-local`; no secrets.
LOCAL_RUN_MODE={mode}
LOCAL_WEB_PORT={ports.web}
LOCAL_SERVER_PORT={ports.server}
LOCAL_MONGO_PORT={ports.mongo}
LOCAL_DOCKER_WEB_PORT={ports.docker_web}
LOCAL_ORIGIN={origin}
"""


def _write(path: Path, text: str) -> None:
    write_atomically(path, text)


def _readable_by_owner_only(path: Path) -> None:
    # Windows keeps a user's profile private already; chmod there only sets read-only.
    if platform.system() != "Windows":
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)


def print_setup_token() -> int:
    token = _existing_setup_token()
    if token is None:
        _say("No local configuration yet. Run `just configure-local` first.")
        return 1
    _say(token)
    return 0


# ---------------------------------------------------------------- reset-local-data


def reset_local_data() -> int:
    settings = _read_just_settings()
    if settings.get("LOCAL_RUN_MODE") == "docker":
        subprocess.run(["docker", "compose", "down", "--volumes"], cwd=REPOSITORY_ROOT, check=True)  # noqa: S607
        _say("Removed the compose containers and their volumes.")
    else:
        server_port = int(settings.get("LOCAL_SERVER_PORT", "8000"))
        if port_answers(server_port):
            _say(f"The server still runs on 127.0.0.1:{server_port}. Stop it (Ctrl+C) first.")
            return 1
        _drop_database()
        _remove_directory(DATA_DIRECTORY)
        _say(f"Dropped the database '{DATABASE_NAME}' and deleted {DATA_DIRECTORY}.")
    _remove_directory(CONNECTOR_DATA_DIRECTORY)
    _say(f"Deleted {CONNECTOR_DATA_DIRECTORY}. Pair the connector again after the next start.")
    _say("The configuration and the setup token stay; create the first administrator again.")
    return 0


def _remove_directory(directory: Path) -> None:
    # Git writes its object files read-only, which Windows refuses to delete as they are.
    def make_writable_and_retry(
        function: Callable[[str], object], path: str, _error: BaseException
    ) -> None:
        Path(path).chmod(stat.S_IWRITE)
        function(path)

    if directory.exists():
        shutil.rmtree(directory, onexc=make_writable_and_retry)


def _drop_database() -> None:
    from pymongo import MongoClient  # noqa: PLC0415 - only this command needs the server's pymongo

    configuration = tomllib.loads(SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    mongo = configuration["mongo"]
    client: MongoClient[dict[str, object]] = MongoClient(
        mongo["connection_url"], serverSelectionTimeoutMS=3000
    )
    try:
        client.drop_database(mongo["database_name"])
    finally:
        client.close()


def _read_just_settings() -> dict[str, str]:
    return read_environment_file(JUST_SETTINGS_FILE)


# ---------------------------------------------------------------- command line


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    match options.command:
        case "check-prerequisites":
            return check_prerequisites(options.mode, options.mongo_port)
        case "configure-local":
            ports = LocalPorts(
                web=options.web_port,
                server=options.server_port,
                mongo=options.mongo_port,
                docker_web=options.docker_web_port,
            )
            return configure_local(options.mode, ports, options.claude_config_dir or None)
        case "setup-token" | "prepare-rg-workspace":
            return (
                print_setup_token() if options.command == "setup-token" else prepare_rg_workspace()
            )
        case "db-start":
            _warn_about_a_url_without_direct_connection()
            return start_database(
                options.mongo_port, SettingsContainerRecord(JUST_SETTINGS_FILE), light=options.light
            )
        case "db-stop":
            return stop_database(options.mongo_port, SettingsContainerRecord(JUST_SETTINGS_FILE))
        case "reset-local-data":
            return reset_local_data()
        case _:
            raise AssertionError(options.command)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="local_setup", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check-prerequisites", "configure-local"):
        command = commands.add_parser(name)
        if name == "configure-local":
            command.add_argument("--claude-config-dir", help="Claude Code login folder for this PC")
        command.add_argument("--mode", choices=("native", "docker"), default="native")
        command.add_argument("--web-port", type=int, default=5173)
        command.add_argument("--server-port", type=int, default=8000)
        command.add_argument("--mongo-port", type=int, default=DEFAULT_MONGO_PORT)
        if name == "configure-local":
            command.add_argument("--docker-web-port", type=int, default=DOCKER_WEB_PORT)
    commands.add_parser("setup-token")
    commands.add_parser("prepare-rg-workspace")
    for name in ("db-start", "db-stop"):
        command = commands.add_parser(name)
        command.add_argument("--mongo-port", type=int, default=DEFAULT_MONGO_PORT)
        if name == "db-start":
            command.add_argument(
                "--light", action="store_true", help="no MongoDB Search: the server's light mode"
            )
    commands.add_parser("reset-local-data")
    return parser


if __name__ == "__main__":
    sys.exit(main())
