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
import socket
import stat
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

type RunMode = Literal["native", "docker"]

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
LOCAL_DIRECTORY: Final = REPOSITORY_ROOT / ".local" / "dmw"
SERVER_CONFIGURATION_FILE: Final = LOCAL_DIRECTORY / "dmw.local.toml"
CONNECTOR_CONFIGURATION_FILE: Final = LOCAL_DIRECTORY / "connector.toml"
COMPOSE_ENVIRONMENT_FILE: Final = LOCAL_DIRECTORY / "compose.env"
MONGO_ENVIRONMENT_FILE: Final = LOCAL_DIRECTORY / "mongo.env"
"""The compose MongoDB's root user and DMW's own user (compose.yaml, security review H-3)."""
JUST_SETTINGS_FILE: Final = LOCAL_DIRECTORY / "settings.env"
DATA_DIRECTORY: Final = LOCAL_DIRECTORY / "data"
CONNECTOR_DATA_DIRECTORY: Final = LOCAL_DIRECTORY / "connector-data"
WORKSPACE_DIRECTORY: Final = LOCAL_DIRECTORY / "workspace"
"""The workspace the connector's profile `annual-reports` opens to reviewed tools."""
WHEELS_DIRECTORY: Final = LOCAL_DIRECTORY / "wheels"
"""First-party wheels the connector's Python tool runtime may install, such as the converter."""
CONNECTOR_TEMPLATE_FILE: Final = REPOSITORY_ROOT / "scripts" / "templates" / "connector.local.toml"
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
DATABASE_NAME: Final = "dmw"
MONGO_CONTAINER: Final = "dmw-mongo"
MONGO_VOLUME: Final = "dmw-mongo-data"
MONGO_IMAGE: Final = "mongo:8.0"
MONGO_START_TIMEOUT_SECONDS: Final = 60
MINIMUM_NODE_MAJOR: Final = 24
SETUP_TOKEN_BYTES: Final = 32
MONGO_PASSWORD_BYTES: Final = 24
MONGO_ROOT_USERNAME: Final = "root"
MONGO_DMW_USERNAME: Final = "dmw"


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
    Prerequisite("Node.js 24", ("node", "--version"), frozenset({"native", "docker"})),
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
        major = re.match(r"v(\d+)", version)
        if major is None or int(major.group(1)) < MINIMUM_NODE_MAJOR:
            return f"too old: Node {MINIMUM_NODE_MAJOR} or newer is needed"
    return None


def _mongo_status(port: int) -> str:
    if _port_answers(port):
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


def configure_local(mode: RunMode, ports: LocalPorts, claude_config_dir: str | None = None) -> int:
    for directory in (LOCAL_DIRECTORY, WORKSPACE_DIRECTORY, WHEELS_DIRECTORY):
        directory.mkdir(parents=True, exist_ok=True)
    setup_token = _existing_setup_token() or secrets.token_urlsafe(SETUP_TOKEN_BYTES)
    credentials = _existing_mongo_credentials() or MongoCredentials.generate()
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
    _write(MONGO_ENVIRONMENT_FILE, _mongo_environment(credentials))
    if claude_config_dir is None and CONNECTOR_CONFIGURATION_FILE.is_file():
        existing = tomllib.loads(CONNECTOR_CONFIGURATION_FILE.read_text(encoding="utf-8"))
        claude_config_dir = (
            existing.get("agents", {})
            .get("claude-code", {})
            .get("env", {})
            .get("CLAUDE_CONFIG_DIR")
        )
    _write(CONNECTOR_CONFIGURATION_FILE, connector_configuration(origin, claude_config_dir))
    _write(JUST_SETTINGS_FILE, _just_settings(mode, ports, origin))
    for secret in (SERVER_CONFIGURATION_FILE, COMPOSE_ENVIRONMENT_FILE, MONGO_ENVIRONMENT_FILE):
        _readable_by_owner_only(secret)
    _say(f"Wrote the local configuration for the {mode} path to {LOCAL_DIRECTORY}:")
    for written in (
        SERVER_CONFIGURATION_FILE,
        COMPOSE_ENVIRONMENT_FILE,
        MONGO_ENVIRONMENT_FILE,
        CONNECTOR_CONFIGURATION_FILE,
        JUST_SETTINGS_FILE,
    ):
        _say(f"  {written.name}")
    _say("MongoDB passwords for Path B are in mongo.env and compose.env (not shown).")
    _say(f"\nMail: {_mail_status(mail_table)}. Optional: `just mail-setup` sends mail through Resend.")
    _say(f"\nThe app's address: {origin}")
    _say("Setup token for the first administrator (`just setup-token` shows it again):")
    _say(f"  {setup_token}")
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
    web_port = DOCKER_WEB_PORT if mode == "docker" else ports.web
    return f"http://127.0.0.1:{web_port}"


def _existing_setup_token() -> str | None:
    if not SERVER_CONFIGURATION_FILE.is_file():
        return None
    configuration = tomllib.loads(SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    accounts = configuration.get("accounts", {})
    token = accounts.get("first_administrator_setup_token") if isinstance(accounts, dict) else None
    return token if isinstance(token, str) and token else None


@dataclass(frozen=True)
class MongoCredentials:
    """The compose MongoDB's passwords: hex, so they need no escaping in a URL."""

    root_password: str
    dmw_password: str

    @classmethod
    def generate(cls) -> MongoCredentials:
        return cls(
            root_password=secrets.token_hex(MONGO_PASSWORD_BYTES),
            dmw_password=secrets.token_hex(MONGO_PASSWORD_BYTES),
        )

    def dmw_connection_url(self, host: str) -> str:
        return (
            f"mongodb://{MONGO_DMW_USERNAME}:{self.dmw_password}@{host}/{DATABASE_NAME}"
            f"?authSource={DATABASE_NAME}"
        )


def _existing_mongo_credentials() -> MongoCredentials | None:
    """The passwords written before: the volume keeps the users they were made with."""
    values = _read_environment_file(MONGO_ENVIRONMENT_FILE)
    root = values.get("MONGO_INITDB_ROOT_PASSWORD")
    dmw = values.get("MONGO_DMW_PASSWORD")
    if not root or not dmw:
        return None
    return MongoCredentials(root_password=root, dmw_password=dmw)


def _existing_credentialed_mongo_url() -> str | None:
    """Path A's `connection_url`, if someone gave it a user (README.md, MongoDB with a
    login); it is kept as it is."""
    if not SERVER_CONFIGURATION_FILE.is_file():
        return None
    configuration = tomllib.loads(SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
    mongo = configuration.get("mongo", {})
    url = mongo.get("connection_url") if isinstance(mongo, dict) else None
    return url if isinstance(url, str) and "@" in url else None


def _server_configuration(
    ports: LocalPorts, setup_token: str, credentialed_mongo_url: str | None = None
) -> str:
    origin = f"http://127.0.0.1:{ports.web}"
    data = DATA_DIRECTORY.as_posix()
    mongo_url = credentialed_mongo_url or f"mongodb://127.0.0.1:{ports.mongo}"
    return f"""\
# DMW server, local development (README.md, Path A). Written by `just configure-local`.
# Git ignores this folder. Every setting: server/src/dmw/kernel/configuration_defaults.toml.

[server]
port = {ports.server}
# The interactive API docs at /api/docs, for local use only.
api_documentation = true
# The web app's dev server forwards the API from here; it names the browser's address.
trusted_proxy_addresses = ["127.0.0.1"]

[mongo]
# A URL with a user is kept when this file is written again.
connection_url = "{mongo_url}"
database_name = "{DATABASE_NAME}"

[accounts]
# Generated for this PC only. Lets the first administrator be created once.
first_administrator_setup_token = "{setup_token}"

# Plain HTTP on 127.0.0.1: the browser drops a Secure cookie there. Local use only.
[accounts.session_cookie]
name = "{_session_cookie_name(origin)}"
secure = false

[content]
repositories_root_directory = "{data}/content-repositories"
search_index_directory = "{data}/search-indexes"

# The web app's dev server is the one origin of app and API.
[threads.live_updates]
allowed_origins = ["{origin}"]

[threads.connector_hub]
public_origin = "{origin}"

[data.knowledge]
store_directory = "{data}/knowledge-store"

[data.identifiers]
iri_base = "{origin}/id"
"""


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


def _mongo_environment(credentials: MongoCredentials) -> str:
    return f"""\
# Read by compose.yaml for the mongo container: its root user, and DMW's user with
# readWrite on the DMW database only (scripts/mongo/create-dmw-user.js). Used when the
# volume is first created; a changed password needs `just reset-local-data`.
# Written by `just configure-local`. Git ignores this folder. Secret: never share it.
MONGO_INITDB_ROOT_USERNAME={MONGO_ROOT_USERNAME}
MONGO_INITDB_ROOT_PASSWORD={credentials.root_password}
MONGO_DMW_DATABASE={DATABASE_NAME}
MONGO_DMW_USERNAME={MONGO_DMW_USERNAME}
MONGO_DMW_PASSWORD={credentials.dmw_password}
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
    text = CONNECTOR_TEMPLATE_FILE.read_text(encoding="utf-8")
    for placeholder, value in replacements.items():
        text = text.replace(placeholder, value)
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
    # The ports are those of Path A; compose.yaml fixes Path B's. Kept for switching back.
    return f"""\
# Read by the justfile. Written by `just configure-local`; no secrets.
LOCAL_RUN_MODE={mode}
LOCAL_WEB_PORT={ports.web}
LOCAL_SERVER_PORT={ports.server}
LOCAL_MONGO_PORT={ports.mongo}
LOCAL_ORIGIN={origin}
"""


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _readable_by_owner_only(path: Path) -> None:
    # Windows keeps a user's profile private already; chmod there only sets read-only.
    if platform.system() != "Windows":
        path.chmod(stat.S_IRUSR | stat.S_IWUSR)


def _read_environment_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    pairs = (line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    return {name.strip(): value.strip() for name, value in pairs}


def print_setup_token() -> int:
    token = _existing_setup_token()
    if token is None:
        _say("No local configuration yet. Run `just configure-local` first.")
        return 1
    _say(token)
    return 0


# ---------------------------------------------------------------- db-start, db-stop


def start_database(port: int) -> int:
    if _port_answers(port):
        _say(f"MongoDB already answers on 127.0.0.1:{port}.")
        return 0
    if shutil.which("docker") is None:
        _say(f"Nothing answers on 127.0.0.1:{port}, and Docker is not installed.")
        _say(_native_service_hint("start"))
        return 1
    state = _container_state()
    if state is None:
        _docker(
            "run", "--detach", "--name", MONGO_CONTAINER,
            "--publish", f"127.0.0.1:{port}:27017",
            "--volume", f"{MONGO_VOLUME}:/data/db", MONGO_IMAGE,
        )  # fmt: skip
    elif state != "running":
        _docker("start", MONGO_CONTAINER)
    return _wait_for_container_mongo(port)


def stop_database() -> int:
    if shutil.which("docker") is not None and _container_state() is not None:
        _docker("stop", MONGO_CONTAINER)
        _say(f"Stopped the container {MONGO_CONTAINER}; its data stays in {MONGO_VOLUME}.")
        return 0
    _say(f"No container {MONGO_CONTAINER}. A natively installed MongoDB runs as a service:")
    _say(_native_service_hint("stop"))
    return 0


def _container_state() -> str | None:
    completed = subprocess.run(  # noqa: S603 - fixed command
        ["docker", "container", "inspect", "--format", "{{.State.Status}}", MONGO_CONTAINER],  # noqa: S607
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    return completed.stdout.strip() if completed.returncode == 0 else None


def _wait_for_container_mongo(port: int) -> int:
    deadline = time.monotonic() + MONGO_START_TIMEOUT_SECONDS
    ping = [
        "docker",
        "exec",
        MONGO_CONTAINER,
        "mongosh",
        "--quiet",
        "--eval",
        "db.runCommand({ ping: 1 }).ok",
    ]
    while time.monotonic() < deadline:
        completed = subprocess.run(ping, capture_output=True, text=True, check=False)  # noqa: S603
        if completed.returncode == 0 and completed.stdout.strip() == "1":
            _say(f"MongoDB runs in the container {MONGO_CONTAINER} on 127.0.0.1:{port}.")
            return 0
        time.sleep(1)
    _say(f"MongoDB did not answer within {MONGO_START_TIMEOUT_SECONDS} s.")
    _say(f"Its log: docker logs {MONGO_CONTAINER}")
    return 1


def _native_service_hint(action: Literal["start", "stop"]) -> str:
    match platform.system():
        case "Windows":
            return f"  In an administrator PowerShell: {action.capitalize()}-Service MongoDB"
        case "Darwin":
            return f"  brew services {action} mongodb-community@8.0"
        case _:
            return f"  sudo systemctl {action} mongod"


def _docker(*arguments: str) -> None:
    subprocess.run(["docker", *arguments], check=True)  # noqa: S603, S607


def _port_answers(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


# ---------------------------------------------------------------- reset-local-data


def reset_local_data() -> int:
    settings = _read_just_settings()
    if settings.get("LOCAL_RUN_MODE") == "docker":
        subprocess.run(["docker", "compose", "down", "--volumes"], cwd=REPOSITORY_ROOT, check=True)  # noqa: S607
        _say("Removed the compose containers and their volumes.")
    else:
        server_port = int(settings.get("LOCAL_SERVER_PORT", "8000"))
        if _port_answers(server_port):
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
    return _read_environment_file(JUST_SETTINGS_FILE)


# ---------------------------------------------------------------- command line


def main(arguments: Sequence[str] | None = None) -> int:
    options = _parser().parse_args(arguments)
    match options.command:
        case "check-prerequisites":
            return check_prerequisites(options.mode, options.mongo_port)
        case "configure-local":
            ports = LocalPorts(
                web=options.web_port, server=options.server_port, mongo=options.mongo_port
            )
            return configure_local(options.mode, ports, options.claude_config_dir or None)
        case "setup-token" | "prepare-rg-workspace":
            return (
                print_setup_token() if options.command == "setup-token" else prepare_rg_workspace()
            )
        case "db-start":
            return start_database(options.mongo_port)
        case "db-stop":
            return stop_database()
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
        command.add_argument("--mongo-port", type=int, default=27017)
    commands.add_parser("setup-token")
    commands.add_parser("prepare-rg-workspace")
    commands.add_parser("db-start").add_argument("--mongo-port", type=int, default=27017)
    commands.add_parser("db-stop")
    commands.add_parser("reset-local-data")
    return parser


if __name__ == "__main__":
    sys.exit(main())
