"""The connectors of the walks' fictional people, each with its own configuration and data
folder, paired with the stack by its person through the app's own approval, run until the walks
end, and then made to forget the stack. Agent logins are linked into a connector's data folder,
never copied: a copied sign-in would refresh and rotate apart from the one it came from.

- A held stack (session.py) runs them on the asking PC: the published release taken out of its
  Windows setup with 7-Zip and never installed (F118: the historians' own setup), with the
  dedicated agent logins of this PC, which never leave it (DMW decision D1).
- A walk job whose walk names `connectors` (job_body.py) runs them on its fleet host: the
  connector built from the app's own commit, with the host's own Codex sign-in, in the job's own
  keychain (keychain.py).

Moved from wf-sandbox's sandbox.py; the folder layout is the one its walk helpers read."""

from __future__ import annotations

import hashlib
import json
import os
import queue
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal, get_args

from gate_runner.common import run

from . import SandboxError
from .accounts import Account, api, session_token
from .stack import Service

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

# The people a held session runs a connector for, when the seed made them.
Role = Literal["administrator", "historian"]
ROLES: Final = get_args(Role)
SEVEN_ZIP: Final = Path(r"C:\Program Files\7-Zip\7z.exe")
# Codex comes with the connector; Claude Code is the PC's own, which skips a download the walks
# don't use (wf-sandbox's decision, A-1).
PROGRAMS: Final = ("--program", "codex=bundled", "--program", "claude-code=own")
# Only an installed connector's own setting differs: no browser ever opens.
CONFIGURATION: Final = '[tool_consent.page]\nopen_browser = "never"\n'
# The wheels `just tool-wheels` builds into a checkout (its `.local/dmw/wheels`): the release
# carries only this repository's own tool wheels, not `embedding`, which comes from a private Git
# repository (connector-installer.md, D-14). A developer's connector finds it there.
TOOL_WHEELS: Final = Path(".local") / "dmw" / "wheels"
# On a fleet host the connector reaches the job's own keychain through its D-Bus session, which
# the connector passes on to its agents. Codex is given a bus that leads nowhere instead, so it
# can never move the host's sign-in out of its home's auth.json into the job's keyring, which
# goes with the job (the orchestrator, 2 Nov 2026).
HOST_CONFIGURATION: Final = (
    CONFIGURATION
    + '\n[agents.codex]\nenv = { DBUS_SESSION_BUS_ADDRESS = "unix:path=/nonexistent/no-bus" }\n'
)
# The connector's own scripted ACP agent, which never reaches a provider: for a walk that needs an
# agent DMW carries no adapter for, whose only permission choice is Auto (connector.md TA-3).
SCRIPTED_AGENT: Final = Path("connector") / "test" / "fakes" / "fakeAcpAgent.mjs"
# Codex's profile folder in a connector's data folder (the connector's dedicated profile, its
# CODEX_HOME): where a login is linked in.
CODEX_PROFILE: Final = "agent-profiles/codex"
LINKED_LOGINS: Final = (CODEX_PROFILE,)
PAIR_SECONDS: Final = 120
FORGET_SECONDS: Final = 60


def with_scripted_agent(configuration: str, node: str, checkout: Path) -> str:
    """`configuration` with an agent `scripted` that runs the checkout's scripted ACP agent."""
    command = [node, str(checkout / SCRIPTED_AGENT)]
    table = json.dumps([part.replace("\\", "/") for part in command])  # noqa: TID251 - a TOML array
    # `user`: the scripted agent has no configuration folder of its own to set aside.
    return f'{configuration}\n[agents.scripted]\ncommand = {table}\nprofile = "user"\n'


@dataclass(frozen=True, slots=True)
class Connector:
    """One person's connector: its folder (connector.toml, data/), its log, what its PC is called
    on the stack's page of PCs, and what its environment adds (a job's keychain session)."""

    label: str
    folder: Path
    log: Path
    variables: Mapping[str, str] = field(default_factory=dict)

    @property
    def configuration(self) -> Path:
        return self.folder / "connector.toml"

    @property
    def data(self) -> Path:
        return self.folder / "data"

    def environment(self) -> dict[str, str]:
        return {**os.environ, **self.variables, "DMW_CONNECTOR_DATA_DIRECTORY": str(self.data)}


def label_of(account: Account) -> str:
    """What a person's PC is called: their first name's, such as ada-pc."""
    return f"{account.name.split()[0].lower()}-pc"


def accounts_in(file: Path) -> dict[str, Account]:
    """The seed's people by their names in its accounts file (seeds.ACCOUNTS_FILE)."""
    found = json.loads(file.read_text(encoding="utf-8"))
    return {
        person: Account(email=entry["email"], name=entry["name"], password=entry["password"])
        for person, entry in found.items()
    }


def extracted(releases: Path, version: str, into: Path) -> Path:
    """`dmw-connector.exe` out of the published setup, its SHA-256 checked against the release's
    SHA256SUMS first; never installed."""
    if not SEVEN_ZIP.is_file():
        message = (
            f"no 7-Zip at {SEVEN_ZIP}: the walkers' connectors are the published Windows release"
        )
        raise SandboxError(message)
    release = releases / version
    setup = release / f"dmw-connector-{version}-windows-x86_64-setup.exe"
    sums: dict[str, str] = {}
    for line in (release / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            sums[name.lstrip("*")] = digest
    if sums.get(setup.name) != hashlib.sha256(setup.read_bytes()).hexdigest():
        message = f"{setup.name}: its SHA-256 differs from the release's SHA256SUMS"
        raise SandboxError(message)
    executable = into / "dmw-connector.exe"
    if not executable.is_file():
        into.mkdir(parents=True, exist_ok=True)
        extract = [str(SEVEN_ZIP), "e", str(setup), "dmw-connector.exe", f"-o{into}", "-y"]
        result = subprocess.run(extract, capture_output=True, text=True, check=False)  # noqa: S603
        if result.returncode != 0 or not executable.is_file():
            message = f"7-Zip could not take dmw-connector.exe out of {setup.name}"
            raise SandboxError(message)
    return executable


def with_tool_wheels(configuration: str, *folders: Path) -> str:
    """`configuration` with each folder that holds wheels as uv's find_links, so a library tool
    that pins `embedding` or `dmw-text-corpus` installs as on a developer's PC; unchanged when
    none does."""
    listed = [folder.as_posix() for folder in folders if any(folder.glob("*.whl"))]
    if not listed:
        return configuration
    if quoted := [folder for folder in listed if "'" in folder]:
        message = f"{quoted[0]}: a folder with a quote can't be a TOML literal string"
        raise SandboxError(message)
    links = ", ".join(f"'{folder}'" for folder in listed)
    return f"{configuration}\n[tool_runtimes.python]\nfind_links = [{links}]\n"


def release_wheels(checkout: Path, into: Path) -> Path:
    """The tool wheels a release carries, built from `checkout` into `into`, for a connector
    built from that checkout's source, which carries none: `just tool-wheels --release` builds
    each package of the checkout and refuses any wheel but the reviewed one tool_wheels.toml
    pins."""
    script = checkout / "scripts" / "tool_wheels.py"
    run([sys.executable, str(script), "--release", "--out", str(into)], checkout)
    return into


def dedicated_logins(logins: Path) -> dict[str, Path]:
    """This PC's dedicated agent logins, in a connector data folder's layout (logins_folder)."""
    return {login: logins / login for login in LINKED_LOGINS}


def host_logins() -> dict[str, Path]:
    """The fleet host's own Codex sign-in, its Codex home as Codex finds it. Only the sign-in
    file's presence is checked, never its content; a host without one fails here, not mid-walk."""
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if not (home / "auth.json").is_file():
        message = f"this host has no Codex sign-in in {home}, though the job's first step saw one"
        raise SandboxError(message)
    return {CODEX_PROFILE: home}


def prepared(
    connector: Connector, logins: Mapping[str, Path], configuration: str = CONFIGURATION
) -> None:
    """Its configuration and data folder, with each login linked in at its place (`logins`:
    the place in the data folder, and the folder it links to)."""
    connector.data.mkdir(parents=True, exist_ok=True)
    if not connector.configuration.is_file():
        connector.configuration.write_text(configuration, encoding="utf-8")
    for login, target in logins.items():
        link = connector.data / login
        if link.exists() or link.is_symlink():
            continue
        if not target.is_dir():
            message = f"no agent login at {target}"
            raise SandboxError(message)
        link.parent.mkdir(parents=True, exist_ok=True)
        if sys.platform == "win32":
            junction = ["cmd", "/c", "mklink", "/J", str(link), str(target)]
            subprocess.run(junction, capture_output=True, check=True)  # noqa: S603
        else:
            link.symlink_to(target, target_is_directory=True)


def unlinked(data: Path, logins: Iterable[str]) -> None:
    """The login links in a connector's data folder gone, never what they point at, so its folder
    can be kept or removed."""
    for login in logins:
        link = data / login
        if link.is_junction():
            os.rmdir(link)  # noqa: PTH106 - removes the junction itself, not its target
        elif link.is_symlink():
            link.unlink()


def pair(command: Sequence[str], connector: Connector, origin: str, account: Account) -> None:
    """Pair it with the stack, approved by its person through the app's own approval. `command`
    starts the connector: the published executable, or Node with a build's entry point."""
    argv = [
        *command, "pair", origin, "--label", connector.label, "--no-browser",
        *PROGRAMS, "--no-run-hint", "--config", str(connector.configuration),
    ]  # fmt: skip
    connector.log.parent.mkdir(parents=True, exist_ok=True)
    with connector.log.open("a", encoding="utf-8") as sink:
        pairing = subprocess.Popen(  # noqa: S603 - the connector
            argv,
            cwd=connector.folder,
            env=connector.environment(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        # Its output is read beside, so the deadline holds even while it prints nothing.
        lines: queue.Queue[str | None] = queue.Queue()
        reader = threading.Thread(target=read_lines, args=(pairing, lines), daemon=True)
        reader.start()
        deadline = time.monotonic() + PAIR_SECONDS
        try:
            while (line := lines.get(timeout=max(0.0, deadline - time.monotonic()))) is not None:
                sink.write(line)
                if line.startswith("Code: "):
                    token = session_token(origin, account)
                    user_code = line.removeprefix("Code: ").strip()
                    approve = f"/connectors/device-authorizations/{user_code}/approve"
                    api(origin, "POST", approve, {}, token)
            code = pairing.wait(max(0.0, deadline - time.monotonic()))
        except (queue.Empty, subprocess.TimeoutExpired) as error:
            pairing.kill()
            pairing.wait()
            message = f"pairing {connector.label} took longer than {PAIR_SECONDS} s"
            raise SandboxError(message) from error
        except BaseException:
            pairing.kill()
            pairing.wait()
            raise
    if code != 0:
        message = f"pairing {connector.label} failed (exit {code}); see {connector.log.name}"
        raise SandboxError(message)


def read_lines(process: subprocess.Popen[str], lines: queue.Queue[str | None]) -> None:
    for line in process.stdout or ():
        lines.put(line)
    lines.put(None)


def started(command: Sequence[str], connector: Connector, origin: str) -> Service:
    run = [*command, "run", "--server", origin, "--config", str(connector.configuration)]
    return Service(run, connector.folder, connector.environment(), connector.log)


def forget(command: Sequence[str], connector: Connector, origin: str) -> str:
    """Make it forget the stack (this server only, never --all); what it answered."""
    argv = [*command, "forget", "--server", origin, "--config", str(connector.configuration)]
    try:
        result = subprocess.run(  # noqa: S603 - the connector
            argv,
            cwd=connector.folder,
            env=connector.environment(),
            input="y\n",
            capture_output=True,
            text=True,
            timeout=FORGET_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return f"no answer within {FORGET_SECONDS} s"
    return f"exit {result.returncode}"


def logins_folder(shared_checkout: Path) -> Path:
    """The dedicated agent logins: DMW_CONNECTOR_DATA_DIRECTORY's, else the shared checkout's,
    as `just verify`'s live turns use them."""
    named = os.environ.get("DMW_CONNECTOR_DATA_DIRECTORY")
    return Path(named) if named else shared_checkout / ".local" / "dmw" / "connector-data"
