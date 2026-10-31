"""Rehearse a server installation on this PC under a fleet hold (docs/deploy.md, D-12).

`submit` puts one fleet job on the queue (kind dmw.gate-local, so it runs on the PC that
holds DMW's local stacks); with `--decides`, naming the deploy that waits on it, it is a deploy
check and ranks with merge gates. The fleet checks the commit out and runs `hold` there, which:

1. writes the rehearsal's installation with `deploy_setup.py configure` for `localhost`, with
   Caddy's own certificate authority, on ports that clash with no developer server;
2. starts compose.yaml + compose.production.yml + compose.caddy.yml with every container
   labelled with the job (`fleet.job`, `dmw.owner=deploy-rehearse`), waits until each is
   healthy, and copies Caddy's root certificate out, for clients that must trust it;
3. samples memory every 30 s (the host's available memory and each container's use) until
   the deadline, the stop file, or two samples under the floor;
4. takes the stack down: with its volumes and built images, or with `--keep` only its
   containers, so the next rehearsal of the same name starts on the same data.

The rehearsal's folder, .local/rehearsals/<name>/, holds the installation, `ready.json` while
the stack runs (origin, certificate, job), `memory.csv` and `result.json` (each container's
peak). Standard library only.
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import os
import re
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Final

import deploy_installation
import deploy_setup
from gate_runner import fleet

if TYPE_CHECKING:
    from collections.abc import Sequence

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
REHEARSALS: Final = REPOSITORY_ROOT / ".local" / "rehearsals"
OWNER_LABEL: Final = "deploy-rehearse"
SAMPLE_SECONDS: Final = 30
DEFAULT_HTTP_PORT: Final = 18080
DEFAULT_HTTPS_PORT: Final = 18443
CADDY_ROOT: Final = "/data/caddy/pki/authorities/local/root.crt"
# The stack's measured peak in the dry run of 28 Oct (docs/deploy.md, D-11) plus the image
# builds and a margin; the containers' limits add up to 6.5 GB.
ASK_RAM_GB: Final = 9
ASK_CORES: Final = 4
# What a rehearsal is expected to hold the host: 1.5 x the longest of seven measured holds
# (2.4 to 5.9 min, fleet attempts of 30-31 Oct). `--hours` stays the hold's deadline only.
EXPECTED_MINUTES: Final = 9
PRIORITY: Final = 500
_MEMORY: Final = re.compile(r"^\s*([0-9.]+)\s*([KMG]i?B)")
_UNITS: Final = {"KiB": 1 / 1024, "KB": 1 / 1024, "MiB": 1, "MB": 1, "GiB": 1024, "GB": 1024}


def _say(text: str) -> None:
    print(text, flush=True)  # noqa: T201 - the job's log


# ---------------------------------------------------------------- submit


def submit(arguments: argparse.Namespace) -> int:
    cli = fleet.fleet_cli()
    if cli is None:
        _say("No fleet CLI: set FLEET_CLI or put `fleet` on PATH.")
        return 1
    if not os.environ.get("FLEET_OWNER"):
        _say("Set FLEET_OWNER to your own thread (fleet-jobs skill): the hold is yours to end.")
        return 1
    commit = subprocess.run(
        ["git", "rev-parse", "--verify", f"{arguments.commit}^{{commit}}"],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    name = arguments.name or f"dmw-rehearse-{commit[:8]}"
    folder = REHEARSALS / name
    folder.mkdir(parents=True, exist_ok=True)
    until = datetime.now(UTC) + timedelta(hours=arguments.hours)
    step = [
        sys.executable,
        "scripts/deploy_rehearse.py",
        "hold",
        "--directory",
        folder.as_posix(),
        "--name",
        name,
        "--until",
        until.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "--http-port",
        str(arguments.http_port),
        "--https-port",
        str(arguments.https_port),
        *(["--keep"] if arguments.keep else []),
    ]
    # A rehearsal that decides a deploy is a deploy check, as a sandbox walk with `--decides` is:
    # it ranks with merge gates under the fleet's grant and says what it decides.
    priority: dict[str, object] = (
        {
            "priority_reason": f"holds a production rehearsal of {commit[:12]} "
            "(`just deploy-rehearse`); creates its own labelled containers and removes them at "
            "the end"
        }
        if arguments.decides is None
        else {"priority_class": fleet.DEPLOY_CHECK_CLASS, "priority_reason": arguments.decides}
    )
    spec: dict[str, object] = {
        "id": f"{name}-{until.strftime('%H%M')}",
        "group": fleet.GROUP,
        "kind": "dmw.gate-local",
        "priority": PRIORITY,
        **priority,
        "est_min": EXPECTED_MINUTES,
        "steps": [step],
        "requires": {"has": ["dmw-local-stack"], "cores": ASK_CORES, "ram_gb": ASK_RAM_GB},
        "inputs": [
            {"name": "checkout", "source": {"git": REPOSITORY_ROOT.as_posix(), "rev": commit}}
        ],
        "owner": os.environ["FLEET_OWNER"],
    }
    job_id = fleet.submit(cli, spec)
    if job_id is None:
        _say("The fleet's coordinator can't be reached; nothing was submitted.")
        return 1
    _say(f"Submitted {job_id}: {commit[:12]} until {until:%H:%M} UTC, folder {folder}.")
    _say(f"Ready when {folder / 'ready.json'} exists (origin, Caddy's root certificate).")
    _say(f"End it early: `just deploy-rehearse-stop {name}`.")
    return 0


def stop(name: str) -> int:
    folder = REHEARSALS / name
    if not folder.is_dir():
        _say(f"No rehearsal {name} in {REHEARSALS}.")
        return 1
    (folder / "stop").write_text("stop\n", encoding="utf-8")
    _say(f"Asked {name} to stop; its hold takes the stack down within {SAMPLE_SECONDS} s.")
    return 0


# ---------------------------------------------------------------- hold (inside the fleet job)


def hold(arguments: argparse.Namespace) -> int:
    folder = Path(arguments.directory)
    results = Path(os.environ.get("FLEET_OUT") or folder / "results")
    results.mkdir(parents=True, exist_ok=True)
    for stale in ("stop", "ready.json", "result.json"):
        (folder / stale).unlink(missing_ok=True)
    installation = deploy_installation.Installation((folder / "install").resolve())
    configured = deploy_setup.main(
        [
            "--directory",
            str(installation.directory),
            "configure",
            "localhost",
            "internal",
            "--name",
            arguments.name,
            "--http-port",
            str(arguments.http_port),
            "--https-port",
            str(arguments.https_port),
        ]
    )
    if configured != 0:
        return configured
    overrides = _overrides(folder, installation, arguments.http_port, arguments.https_port)
    compose = [*installation.compose(), "--file", str(overrides)]
    started = time.monotonic()
    up = _logged([*compose, "up", "--build", "--detach", "--wait"], results / "up.log")
    result: dict[str, object] = {"up_exit": up, "up_seconds": round(time.monotonic() - started)}
    reason = f"compose up failed ({up})"
    peaks: dict[str, float] = {}
    if up == 0:
        _copy_root_certificate(arguments.name, folder)
        ready = {
            "origin": installation.origin(),
            "certificate": str(folder / "caddy-root.crt"),
            "job": os.environ.get("FLEET_JOB"),
            "until": arguments.until,
            "installation": str(installation.directory),
        }
        # Bare Python, without the server's dmw.kernel.json_forms, as gate_runner.fleet.
        ready_text = json.dumps(ready, indent=2)  # noqa: TID251
        (folder / "ready.json").write_text(ready_text + "\n", encoding="utf-8")
        _say(f"Ready: {installation.origin()}")
        reason = _sample_until_done(folder, results, arguments, peaks)
    down = ["down", "--remove-orphans"] + (
        [] if arguments.keep else ["--volumes", "--rmi", "local"]
    )
    result |= {
        "reason": reason,
        "down_exit": _logged([*compose, *down], results / "down.log"),
        "peak_mib": peaks,
        "kept_volumes": arguments.keep,
    }
    (folder / "ready.json").unlink(missing_ok=True)
    result_text = json.dumps(result, indent=2)  # noqa: TID251 - bare Python, as above
    (folder / "result.json").write_text(result_text + "\n", encoding="utf-8")
    _say(f"Took the rehearsal down: {reason}. {folder / 'result.json'}")
    return up or int(result["down_exit"])  # type: ignore[call-overload]


def _overrides(
    folder: Path, installation: deploy_installation.Installation, http_port: int, https_port: int
) -> Path:
    """A compose file that labels every service with the job, so the fleet can prove they're
    its, and publishes Caddy on this PC's loopback alone: a rehearsal is no server."""
    services = subprocess.run(
        [*installation.compose(), "config", "--services"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    job = os.environ.get("FLEET_JOB", "")
    lines = ["services:"]
    for service in services:
        lines += [
            f"  {service}:",
            "    labels:",
            f'      fleet.job: "{job}"',
            f"      dmw.owner: {OWNER_LABEL}",
        ]
        if service == "caddy":
            lines += [
                "    ports: !override",
                f'      - "127.0.0.1:{http_port}:80"',
                f'      - "127.0.0.1:{https_port}:443"',
                f'      - "127.0.0.1:{https_port}:443/udp"',
            ]
    path = folder / "overrides.yml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _logged(command: list[str], log: Path) -> int:
    with log.open("w", encoding="utf-8") as output:
        return subprocess.run(
            command, stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, check=False
        ).returncode


def _copy_root_certificate(name: str, folder: Path) -> None:
    caddy = f"{name}-caddy-1"
    subprocess.run(
        ["docker", "cp", f"{caddy}:{CADDY_ROOT}", str(folder / "caddy-root.crt")], check=True
    )


def _sample_until_done(
    folder: Path, results: Path, arguments: argparse.Namespace, peaks: dict[str, float]
) -> str:
    deadline = datetime.strptime(arguments.until, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    job = os.environ.get("FLEET_JOB", "")
    memory = results / "memory.csv"
    memory.write_text("time,available_gb,containers_mib\n", encoding="utf-8")
    low = 0
    while datetime.now(UTC) < deadline:
        if (folder / "stop").exists():
            return "stop file"
        available = _available_gb()
        used = _container_mib(job)
        for container, mib in used.items():
            peaks[container] = max(peaks.get(container, 0.0), mib)
        cells = ";".join(f"{name}={mib:.0f}" for name, mib in sorted(used.items()))
        with memory.open("a", encoding="utf-8") as table:
            table.write(f'{datetime.now(UTC):%H:%M:%S},{available:.2f},"{cells}"\n')
        with contextlib.suppress(OSError):
            (folder / "memory.csv").write_bytes(memory.read_bytes())
        low = low + 1 if available < arguments.min_available_gb else 0
        if low >= 2:
            return f"available memory under {arguments.min_available_gb} GB twice"
        time.sleep(SAMPLE_SECONDS)
    return "deadline"


def _container_mib(job: str) -> dict[str, float]:
    names = subprocess.run(
        ["docker", "ps", "--filter", f"label=fleet.job={job}", "--format", "{{.Names}}"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    if not names:
        return {}
    stats = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}}", *names],
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    used: dict[str, float] = {}
    for line in stats.splitlines():
        name, _, usage = line.partition(" ")
        if match := _MEMORY.match(usage):
            used[name] = float(match[1]) * _UNITS[match[2]]
    return used


def _available_gb() -> float:
    if sys.platform == "win32":

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_ulong),
                ("load", ctypes.c_ulong),
                ("total", ctypes.c_ulonglong),
                ("available", ctypes.c_ulonglong),
                ("total_page", ctypes.c_ulonglong),
                ("available_page", ctypes.c_ulonglong),
                ("total_virtual", ctypes.c_ulonglong),
                ("available_virtual", ctypes.c_ulonglong),
                ("available_extended", ctypes.c_ulonglong),
            ]

        status = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        available = float(status.available) / 2**30
    else:
        lines = Path("/proc/meminfo").read_text(encoding="ascii").splitlines()
        kibibytes = [int(line.split()[1]) for line in lines if line.startswith("MemAvailable:")]
        available = kibibytes[0] / 2**20 if kibibytes else 0.0
    return available


# ---------------------------------------------------------------- command line


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if arguments.command == "submit":
        return submit(arguments)
    if arguments.command == "stop":
        return stop(arguments.name)
    return hold(arguments)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("submit", "hold"):
        sub = commands.add_parser(command)
        sub.add_argument(
            "--keep", action="store_true", help="keep the volumes and images at the end"
        )
        sub.add_argument("--http-port", type=int, default=DEFAULT_HTTP_PORT)
        sub.add_argument("--https-port", type=int, default=DEFAULT_HTTPS_PORT)
        if command == "submit":
            sub.add_argument("commit", nargs="?", default="HEAD")
            sub.add_argument("--hours", type=float, default=2.0, help="how long the hold lasts")
            sub.add_argument("--name", help="the rehearsal's name (default dmw-rehearse-<commit>)")
            sub.add_argument(
                "--decides",
                type=_decision,
                metavar="TEXT",
                help="the deploy that waits on this rehearsal: it ranks with merge gates",
            )
        else:
            sub.add_argument("--directory", required=True)
            sub.add_argument("--name", required=True)
            sub.add_argument("--until", required=True, help="UTC, such as 2026-10-28T19:45:00Z")
            sub.add_argument("--min-available-gb", type=float, default=4.5)
    stop_command = commands.add_parser("stop")
    stop_command.add_argument("name")
    return parser


def _decision(text: str) -> str:
    if not text.strip():
        message = "--decides names the deploy that waits on this rehearsal"
        raise argparse.ArgumentTypeError(message)
    return text.strip()


if __name__ == "__main__":
    sys.exit(main())
