"""The walkers' connectors on the asking PC, for a held stack (session.py): the published release
taken out of its Windows setup with 7-Zip and never installed (F118: the historians' own setup),
each with its own configuration and data folder, paired with the stack by its person through the
app's own approval, run until the session ends, and then made to forget the stack. The dedicated
agent logins are linked, never copied, and never leave this PC (DMW decision D1). Moved from
wf-sandbox's sandbox.py; the folder layout is the one its walk helpers read."""

from __future__ import annotations

import hashlib
import os
import queue
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, get_args

from . import SandboxError
from .accounts import Account, api, session_token
from .stack import Service

# The people a held session runs a connector for, when the seed made them.
Role = Literal["administrator", "historian"]
ROLES: Final = get_args(Role)
SEVEN_ZIP: Final = Path(r"C:\Program Files\7-Zip\7z.exe")
# What each person's PC is called on the stack's page of PCs.
LABELS: Final[dict[Role, str]] = {"historian": "konrad-pc", "administrator": "ada-pc"}
# Codex comes with the connector; Claude Code is the PC's own, which skips a download the walks
# don't use (wf-sandbox's decision, A-1).
PROGRAMS: Final = ("--program", "codex=bundled", "--program", "claude-code=own")
# Only an installed connector's own setting differs: no browser ever opens.
CONFIGURATION: Final = '[tool_consent.page]\nopen_browser = "never"\n'
LINKED_LOGINS: Final = ("agent-profiles/codex",)
PAIR_SECONDS: Final = 120
FORGET_SECONDS: Final = 60


@dataclass(frozen=True, slots=True)
class Connector:
    """One person's connector in the run folder (connectors/<role>/, logs/connector-<role>.log)."""

    role: Role
    folder: Path
    log: Path

    @property
    def configuration(self) -> Path:
        return self.folder / "connector.toml"

    @property
    def data(self) -> Path:
        return self.folder / "data"

    def environment(self) -> dict[str, str]:
        return {**os.environ, "DMW_CONNECTOR_DATA_DIRECTORY": str(self.data)}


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


def prepared(connector: Connector, logins: Path) -> None:
    """Its configuration and data folder, with the dedicated agent logins linked in."""
    connector.data.mkdir(parents=True, exist_ok=True)
    if not connector.configuration.is_file():
        connector.configuration.write_text(CONFIGURATION, encoding="utf-8")
    for login in LINKED_LOGINS:
        link, target = connector.data / login, logins / login
        if link.exists():
            continue
        if not target.is_dir():
            message = f"no dedicated login at {target}"
            raise SandboxError(message)
        link.parent.mkdir(parents=True, exist_ok=True)
        junction = ["cmd", "/c", "mklink", "/J", str(link), str(target)]
        subprocess.run(junction, capture_output=True, check=True)  # noqa: S603


def unlinked(connector: Connector) -> None:
    """The login links gone, never what they point at, so the run folder can be kept or removed."""
    for login in LINKED_LOGINS:
        link = connector.data / login
        if link.is_junction() or link.is_symlink():
            os.rmdir(link)  # noqa: PTH106 - removes the junction itself, not its target


def pair(executable: Path, connector: Connector, origin: str, account: Account) -> None:
    """Pair it with the stack, approved by its person through the app's own approval."""
    argv = [
        str(executable), "pair", origin, "--label", LABELS[connector.role], "--no-browser",
        *PROGRAMS, "--no-run-hint", "--config", str(connector.configuration),
    ]  # fmt: skip
    connector.log.parent.mkdir(parents=True, exist_ok=True)
    with connector.log.open("a", encoding="utf-8") as sink:
        pairing = subprocess.Popen(  # noqa: S603 - the published connector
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
            message = f"pairing {LABELS[connector.role]} took longer than {PAIR_SECONDS} s"
            raise SandboxError(message) from error
        except BaseException:
            pairing.kill()
            pairing.wait()
            raise
    if code != 0:
        message = f"pairing {LABELS[connector.role]} failed (exit {code}); see {connector.log.name}"
        raise SandboxError(message)


def read_lines(process: subprocess.Popen[str], lines: queue.Queue[str | None]) -> None:
    for line in process.stdout or ():
        lines.put(line)
    lines.put(None)


def started(executable: Path, connector: Connector, origin: str) -> Service:
    run = [str(executable), "run", "--server", origin, "--config", str(connector.configuration)]
    return Service(run, connector.folder, connector.environment(), connector.log)


def forget(executable: Path, connector: Connector, origin: str) -> str:
    """Make it forget the stack (this server only, never --all); what it answered."""
    argv = [str(executable), "forget", "--server", origin, "--config", str(connector.configuration)]
    try:
        result = subprocess.run(  # noqa: S603 - the published connector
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
