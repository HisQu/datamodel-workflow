"""NRESE's server binary for a DMW installation (ADR-0049 decision 4, docs/deploy.md): built once
per pin, the artefact `just deploy-archive` ships.

`submit` (on this PC, `just nrese-artefact`) runs `collect` as a fleet job on a Docker host and
keeps what it wrote in `ARTEFACTS/<pin>/`, one store per PC beside GTA's mirror, holding the pin's
build and the one before it; it removes older builds it made. `collect`, the job's step, takes the
image the exchange lane runs (`just nrese-build` where the host lacks it: one build per pin),
copies its binary out, checks that the binary names the pin, and writes beside it its SHA-256,
OWL-RS's two licence texts from the pin's tree (one anonymous shallow fetch) and build.json.
`verified` is what deploy-archive reads of a build: each part once, checked. Nothing of DMW goes
into NRESE's image or source.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pinned_versions
from docker_command import run_docker
from gate_runner import fleet
from gate_runner.common import GateError, run, tool
from gate_runner.plan import LANES, Need
from gate_runner.runs import docker_lines
from local_setup import REPOSITORY_ROOT

if TYPE_CHECKING:
    from collections.abc import Mapping

ARTEFACTS: Final = Path("~/fleet/cache/dmw-gate/nrese-artefacts")
"""One store per PC beside GTA's mirror (gate_runner.gta_input.MIRROR), whichever checkout packs."""
MADE_FILE: Final = "made.json"
"""The pins whose builds `submit` made, oldest first: the only folders it removes."""
KEPT_PINS: Final = 2
"""The pin's build and the one before it, so a rollback's archive can still be packed."""
BINARY: Final = "nrese-server"
DIGEST_FILE: Final = "nrese-server.sha256"
LICENCES: Final = ("LICENSE-MIT", "LICENSE-APACHE")
BUILD_FILE: Final = "build.json"
PARTS: Final = (BINARY, DIGEST_FILE, *LICENCES, BUILD_FILE)
BINARY_IN_IMAGE: Final = "/usr/local/bin/nrese-server"
"""Where OWL-RS's image keeps the binary (its Dockerfile's last stage)."""
PIN_FORM: Final = re.compile(r"[0-9a-f]{40}")
GIT_SECONDS: Final = 300
"""Each git call of the licences' fetch: seconds on a fleet host (about 3 s, 20 Dec)."""
RESULTS_SECONDS: Final = 600
"""Fetching the job's results, about 41 MB: seconds over the fleet's link."""
DEADLINES: Final = fleet.Deadlines(run_minutes=30, start_minutes=60)
"""Run: the build where the host lacked the image took 8 minutes on khaleesi-wsl (20 Dec, 22:11
to 22:19), the copy and the fetch seconds. Start: an operator waits for it, so past an hour in the
queue the fleet drops it and `submit` says so, rather than building unseen later."""
ESTIMATE_MINUTES: Final = 8
"""The measured run above."""
RECIPE: Final = "just nrese-artefact"


def copied_binary(
    docker: str,
    image: str,
    target: Path,
    *,
    labels: Mapping[str, str],
    environment: Mapping[str, str] | None = None,
) -> Path:
    """NRESE's binary copied out of `image` to `target`: the one copy step (the exchange lane's
    test of the child takes it too). The container made for the copy never starts; it carries
    `labels`, so a cleanup finds it if the copy is cut short, and goes with its image's volume."""
    target.parent.mkdir(parents=True, exist_ok=True)
    named = [f"--label={key}={value}" for key, value in labels.items()]
    created = docker_lines(docker, "create", *named, image, env=environment)[-1].strip()
    try:
        source = f"{created}:{BINARY_IN_IMAGE}"
        docker_lines(docker, "cp", source, str(target), env=environment)
    finally:
        docker_lines(docker, "rm", "--volumes", created, env=environment)
    return target


def _just(name: str) -> str:
    """A value the justfile owns (the image's tag, the CPU level, the source)."""
    return run([tool("just"), "--evaluate", name], REPOSITORY_ROOT, quiet=True).strip()


def _git(*arguments: str) -> bytes:
    """A bounded git call that asks for no credential (OWL-RS is read anonymously)."""
    argv = [tool("git"), "-c", "credential.helper=", *arguments]
    try:
        done = subprocess.run(argv, capture_output=True, check=False, timeout=GIT_SECONDS)  # noqa: S603
    except subprocess.TimeoutExpired:
        message = f"`git {' '.join(arguments)}` did not end within {GIT_SECONDS} s."
        raise GateError(message) from None
    if done.returncode:
        message = f"`git {' '.join(arguments)}` failed: {done.stderr.decode().strip()}"
        raise GateError(message)
    return done.stdout


def collect(out: Path) -> None:
    """The fleet job's step, in a checkout of the commit whose pin it builds."""
    pin = pinned_versions.load().built_images["nrese"]
    image, docker = _just("nrese_image"), tool("docker")
    if run_docker([docker, "image", "inspect", image, "--format", "{{.Id}}"]).returncode:
        run([tool("just"), "nrese-build"], REPOSITORY_ROOT)  # within the job's run deadline
    image_id = docker_lines(docker, "image", "inspect", image, "--format", "{{.Id}}")[0]
    binary = copied_binary(docker, image, out / BINARY, labels={"dmw.nrese-artefact": pin})
    named = run([str(binary), "--version"], REPOSITORY_ROOT, quiet=True).strip()
    if named.split()[-1:] != [pin]:
        message = f"the binary of {image} names itself {named!r}, not the pin {pin}"
        raise GateError(message)
    with tempfile.TemporaryDirectory(prefix="dmw-nrese-source-") as bare:
        _git("init", "--quiet", "--bare", bare)
        _git("-C", bare, "fetch", "--quiet", "--depth", "1", _just("nrese_source"), pin)
        for licence in LICENCES:
            (out / licence).write_bytes(_git("-C", bare, "show", f"FETCH_HEAD:{licence}"))
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    (out / DIGEST_FILE).write_text(f"{digest}  {BINARY}\n", encoding="utf-8")
    build = {
        "commit": pin,
        "sha256": digest,
        "cpu": _just("nrese_target_cpu"),
        "version": named,
        "image": image_id,
    }
    text = json.dumps(build, indent=2)  # noqa: TID251 - bare Python, as deploy_archive
    (out / BUILD_FILE).write_text(text + "\n", encoding="utf-8")


def verified(folder: Path, pin: str) -> dict[str, bytes]:
    """Each part of the build of `pin` in `folder`, read once: the whole build, of that pin, its
    binary the one built; else GateError naming the recipe that builds it."""
    if missing := [name for name in PARTS if not (folder / name).is_file()]:
        message = (
            f"No NRESE build for pin {pin[:7]} ({folder} lacks {', '.join(missing)}): "
            f"run `{RECIPE}` (a fleet job, about {ESTIMATE_MINUTES} minutes)."
        )
        raise GateError(message)
    parts = {name: (folder / name).read_bytes() for name in PARTS}
    try:
        build = json.loads(parts[BUILD_FILE])
        commit, recorded = build["commit"], build["sha256"]
    except (ValueError, TypeError, KeyError):
        message = f"The NRESE build record in {folder} cannot be read: run `{RECIPE}`."
        raise GateError(message) from None
    if commit != pin:
        message = f"The NRESE build in {folder} is of {commit}, not the pin {pin}: run `{RECIPE}`."
        raise GateError(message)
    digest = hashlib.sha256(parts[BINARY]).hexdigest()
    if recorded != digest or parts[DIGEST_FILE].decode().split()[:1] != [digest]:
        message = f"The NRESE binary in {folder} is not the one built: run `{RECIPE}`."
        raise GateError(message)
    return parts


def submit() -> int:
    """`just nrese-artefact`: the pin of HEAD's versions.toml built by a fleet job, kept here."""
    cli, owner = fleet.fleet_cli(), fleet.owner()
    if cli is None or owner is None:
        _say("Set FLEET_OWNER and put `fleet` on PATH (or FLEET_CLI).")
        return 1
    commit = run([tool("git"), "rev-parse", "HEAD"], REPOSITORY_ROOT, quiet=True).strip()
    shown = run([tool("git"), "show", f"{commit}:versions.toml"], REPOSITORY_ROOT, quiet=True)
    pin = pinned_versions.parse(shown).built_images["nrese"]
    ask = LANES["exchange"].ask  # the lane that builds the same image where its host lacks it
    step = ["sh", "-c", fleet.LINUX_STEP, "artefact", "scripts/nrese_artefact.py", "collect"]
    checkout = {"git": REPOSITORY_ROOT.as_posix(), "rev": commit}
    spec: dict[str, object] = {
        "id": f"dmw-nrese-artefact-{pin[:7]}-{secrets.token_hex(2)}",
        "group": fleet.GROUP,
        "kind": fleet.KINDS[frozenset({Need.DOCKER})],
        "priority": fleet.PRIORITY,
        "priority_reason": f"NRESE's binary for DMW's deploy archive at pin {pin[:7]}",
        "est_min": ESTIMATE_MINUTES,
        "step_deadline_min": DEADLINES.run_minutes,
        "start_deadline_min": DEADLINES.start_minutes,
        "steps": [step],
        "requires": {
            "os": "linux",
            "has": [fleet.CAPABILITIES[Need.DOCKER]],
            "cores": ask.cores,
            "ram_gb": ask.ram_gb,
        },
        "inputs": [{"name": "checkout", "source": checkout}],
        "owner": owner,
    }
    if (job_id := fleet.submit(cli, spec)) is None:
        _say("The fleet's coordinator can't be reached; nothing was submitted.")
        return 1
    _say(f"Submitted {job_id}: NRESE at {pin[:7]}.")
    deadline = time.monotonic() + DEADLINES.waiter_minutes * 60
    if (state := fleet.wait(cli, job_id, deadline).get("state")) != fleet.DONE:
        _say(f"{job_id} ended {state}: `fleet why {job_id}` says why.")
        return 1
    kept = _kept(pin, _fetched(cli, job_id, pin))
    keep_recent(pin)
    print(kept)  # noqa: T201 - a command's answer
    return 0


def _fetched(cli: str, job_id: str, pin: str) -> dict[str, bytes]:
    """The job's build of `pin`, fetched and checked."""
    with tempfile.TemporaryDirectory(prefix="dmw-nrese-artefact-") as fetched:
        try:
            answer = fleet.call(cli, "results", job_id, "--to", fetched, timeout=RESULTS_SECONDS)
        except subprocess.TimeoutExpired:
            answer = None
        found = next(Path(fetched).glob(f"*/nrese/{BINARY}"), None)
        if answer is None or answer.returncode or found is None:
            message = f"The results of {job_id} could not be fetched: `fleet results {job_id}`."
            raise GateError(message)
        return verified(found.parent, pin)


def _kept(pin: str, parts: dict[str, bytes]) -> Path:
    """The checked build of `pin` written to its folder in the store, replacing what was there."""
    kept = ARTEFACTS.expanduser() / pin
    if kept.exists():
        shutil.rmtree(kept)
    kept.mkdir(parents=True)
    for name, content in parts.items():
        (kept / name).write_bytes(content)
    return kept


def keep_recent(pin: str) -> None:
    """Record `pin` as made; remove the folders of pins made before the kept ones."""
    store = ARTEFACTS.expanduser()
    made_file = store / MADE_FILE
    text = made_file.read_text(encoding="utf-8") if made_file.is_file() else "[]"
    recorded = json.loads(text)
    made = [each for each in recorded if isinstance(each, str) and PIN_FORM.fullmatch(each)]
    made = [*(each for each in made if each != pin), pin]
    for old in made[:-KEPT_PINS]:
        shutil.rmtree(store / old, ignore_errors=True)
    made_file.write_text(json.dumps(made[-KEPT_PINS:]) + "\n", encoding="utf-8")  # noqa: TID251


def _say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)  # noqa: T201 - a command's answer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("submit", help="build the pin's artefact as a fleet job and keep it here")
    commands.add_parser("collect", help="the fleet job's step: the artefact into its results")
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "collect":
            out = Path(os.environ["FLEET_OUT"]) / "nrese"
            out.mkdir(parents=True, exist_ok=True)
            collect(out)
            return 0
        return submit()
    except GateError as error:
        _say(str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
