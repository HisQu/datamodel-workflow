"""NRESE's server binary for a DMW installation (ADR-0049 decision 4, docs/deploy.md): built once
per pin, the artefact `just deploy-archive` ships.

`submit` (on this PC, `just nrese-artefact`) runs `collect` as a fleet job on a Docker host and
keeps what it wrote in `ARTEFACTS/<pin>/`, one store per PC beside GTA's mirror, holding the pin's
build and the one before it; it removes older builds it made. `collect`, the job's step, builds the
pin with `just nrese-build`, the one maker of the image the exchange lane runs (its cache keeps a
build the host made before quick), so it never reads an image found under the tag by another way;
it copies the binary out, checks that it names the pin, and writes beside it its SHA-256,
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
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pinned_versions
from docker_command import DockerUnanswered, run_docker
from docker_labels import label_arguments, owned
from gate_runner import fleet
from gate_runner.common import NRESE_COPY, GateError, capture, limit_arguments, run, tool
from gate_runner.declared import holding
from gate_runner.plan import BUILD_HOST, BUILD_PIN, LANES
from gate_runner.runs import docker_lines
from local_setup import REPOSITORY_ROOT

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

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
IMAGE_LABEL: Final = "dmw.nrese-artefact"
"""The pin on each image `just nrese-build` makes (the justfile writes it)."""
BUILD_TRIES: Final = 3
NO_IMAGE: Final = re.compile(r"No such image", re.IGNORECASE)
BINARY_IN_IMAGE: Final = "/usr/local/bin/nrese-server"
"""Where OWL-RS's image keeps the binary (its Dockerfile's last stage)."""
PIN_FORM: Final = re.compile(r"[0-9a-f]{40}")
GIT_SECONDS: Final = 300
"""Each git call of the licences' fetch: seconds on a fleet host (about 3 s, 20 Dec)."""
RESULTS_SECONDS: Final = 600
"""Fetching the job's results, about 41 MB: seconds over the fleet's link."""
DEADLINES: Final = fleet.Deadlines(run_minutes=30, start_minutes=60)
"""Run: a build where the host held none took 8 minutes on khaleesi-wsl (20 Dec, 22:11 to 22:19);
a cached one, the copy and the fetch take seconds. Start: an operator waits for it, so past an
hour in the queue the fleet drops it and `submit` says so, rather than building unseen later."""
ESTIMATE_MINUTES: Final = 8
"""The measured run above."""
RECIPE: Final = "just nrese-artefact"
"""Built in a checkout of the commit it is given, so a build for an older commit is its pin's."""


def held(docker: str, image: str, *, name: str, labels: Mapping[str, str]) -> bool:
    """A container `name` made from this host's `image`, never started: while it stands, Docker
    refuses to remove the image. False when the host lacks the image. It carries `labels`, so a
    cleanup finds it, and the limits a fleet job declares it with (NRESE_COPY)."""
    made = run_docker(
        [
            docker, "create", "--pull=never", f"--name={name}",
            *limit_arguments(NRESE_COPY), *label_arguments(labels), image,
        ]
    )  # fmt: skip
    if made.returncode and not NO_IMAGE.search(made.stderr):
        message = f"`docker create {image}` failed: {made.stderr.strip()[-500:]}"
        raise GateError(message)
    return made.returncode == 0


def copied_binary(docker: str, container: str, target: Path) -> Path:
    """NRESE's binary copied to `target` out of the `container` that holds its image (held)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    docker_lines(docker, "cp", f"{container}:{BINARY_IN_IMAGE}", str(target))
    return target


def build_and_hold(build: Callable[[], object], hold: Callable[[], bool]) -> None:
    """NRESE's image built and held (held). Between the two another job's build of another pin may
    remove it as an older one: then it is built again, from the cache."""
    for _ in range(BUILD_TRIES):
        build()
        if hold():
            return
    message = f"NRESE's image was built {BUILD_TRIES} times; another job removed it each time"
    raise GateError(message)


def remove_older(docker: str, pin: str) -> None:
    """After a build of `pin`: this host's images that `just nrese-build` labelled with another
    pin go, each by its own id. Docker refuses one that a container uses, and none is forced; what
    stays is said. Nothing else is touched: no image without our label, no build cache."""
    try:
        listing = [docker, "image", "ls", "--quiet", "--no-trunc", f"--filter=label={IMAGE_LABEL}"]
        for image in dict.fromkeys(run_docker(listing).stdout.split()):
            shown = f'{{{{index .Config.Labels "{IMAGE_LABEL}"}}}}'
            labelled = run_docker([docker, "image", "inspect", f"--format={shown}", image])
            other = labelled.stdout.strip()
            if PIN_FORM.fullmatch(other) is None or other == pin:
                continue
            gone = run_docker([docker, "image", "rm", image])
            outcome = "removed" if gone.returncode == 0 else f"kept: {gone.stderr.strip()[-200:]}"
            sys.stdout.write(f"NRESE's image of pin {other[:7]} ({image[:19]}): {outcome}\n")
    except DockerUnanswered as error:
        sys.stdout.write(f"NRESE's older images were not looked at: {error}\n")


def _just(name: str) -> str:
    """A value the justfile owns (the image's tag, the CPU level, the source)."""
    return run([tool("just"), "--evaluate", name], REPOSITORY_ROOT, quiet=True).strip()


def _git(*arguments: str) -> bytes:
    """A bounded git call that asks for no credential (OWL-RS is read anonymously)."""
    argv = [tool("git"), "-c", "credential.helper=", *arguments]
    try:
        done = subprocess.run(  # noqa: S603 - git with our own arguments
            argv, capture_output=True, check=False, timeout=GIT_SECONDS
        )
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
    # Always: an image under the tag may have been made some other way (by hand, an older
    # recipe); this build of the pin's source points the tag at what it built.
    holder = f"dmw-nrese-artefact-{secrets.token_hex(4)}"
    # The fleet knows its job's containers by this label.
    labels = {**owned("nrese"), "fleet.job": os.environ["FLEET_JOB"]}
    build_and_hold(
        partial(run, [tool("just"), "nrese-build"], REPOSITORY_ROOT),
        partial(held, docker, image, name=holder, labels=labels),
    )
    try:
        binary = copied_binary(docker, holder, out / BINARY)
    finally:
        docker_lines(docker, "rm", "--volumes", holder)
    remove_older(docker, pin)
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
    }
    text = json.dumps(build, indent=2)  # noqa: TID251 - bare Python, as deploy_archive
    (out / BUILD_FILE).write_text(text + "\n", encoding="utf-8")


def verified(folder: Path, pin: str, recorded: str | None, *, of: str = "HEAD") -> dict[str, bytes]:
    """Each part of the build of `pin` in `folder`, read once: the whole build, of that pin, its
    binary the one built and, where `of` records one, of that sha256; else GateError naming what
    works for commit `of`."""
    remedy = f"run `{RECIPE} {of}` (a fleet job, about {ESTIMATE_MINUTES} minutes)"
    if missing := [name for name in PARTS if not (folder / name).is_file()]:
        lacks = ", ".join(missing)
        message = f"No NRESE build for pin {pin[:7]} ({folder} lacks {lacks}): {remedy}."
        raise GateError(message)
    parts = {name: (folder / name).read_bytes() for name in PARTS}
    try:
        build = json.loads(parts[BUILD_FILE])
        built, noted = build["commit"], build["sha256"]
        listed = parts[DIGEST_FILE].decode().split()[:1]
    except (ValueError, TypeError, KeyError):
        message = f"The NRESE build record in {folder} cannot be read: {remedy}."
        raise GateError(message) from None
    if built != pin:
        message = f"The NRESE build in {folder} is of {built}, not the pin {pin}: {remedy}."
        raise GateError(message)
    digest = hashlib.sha256(parts[BINARY]).hexdigest()
    if noted != digest or listed != [digest]:
        message = f"The NRESE binary in {folder} is not the one built: {remedy}."
        raise GateError(message)
    if recorded is not None and digest != recorded:
        message = (
            f"The NRESE build in {folder} is sha256 {digest}; versions.toml at {of} records "
            f"{recorded}. If the pin just moved, record this hash beside it; else do not ship it."
        )
        raise GateError(message)
    return parts


def submit(revision: str) -> int:
    """`just nrese-artefact [commit]`: the pin of the commit's versions.toml built by a fleet job
    in a checkout of that commit, kept here."""
    cli, owner = fleet.fleet_cli(), fleet.owner()
    if cli is None or owner is None:
        _say("Set FLEET_OWNER and put `fleet` on PATH (or FLEET_CLI).")
        return 1
    resolve = [tool("git"), "rev-parse", "--verify", f"{revision}^{{commit}}"]
    commit = run(resolve, REPOSITORY_ROOT, quiet=True).strip()
    shown = run([tool("git"), "show", f"{commit}:versions.toml"], REPOSITORY_ROOT, quiet=True)
    pins = pinned_versions.parse(shown)
    pin, recorded = pins.built_images["nrese"], pins.built_digests.get("nrese")
    exchange = LANES["exchange"]  # the lane that builds the same image where its host lacks it
    ask = exchange.ask
    step = ["sh", "-c", fleet.LINUX_STEP, "artefact", "scripts/nrese_artefact.py", "collect"]
    checkout = {"git": REPOSITORY_ROOT.as_posix(), "rev": commit}
    # The job runs the commit's own code; an older one's, for a rollback, limits no container.
    code = [tool("git"), "show", f"{commit}:scripts/nrese_artefact.py"]
    limited, needs = "NRESE_COPY" in capture(code, cwd=REPOSITORY_ROOT).stdout, exchange.needs
    declared = {"spec": fleet.DECLARED_CONTAINERS_SPEC, "containers": [NRESE_COPY]}
    spec: dict[str, object] = {
        "id": f"dmw-nrese-artefact-{pin[:7]}-{secrets.token_hex(2)}",
        "group": fleet.GROUP,
        "kind": fleet.DECLARED_KIND if limited else fleet.KINDS[needs],
        **(declared if limited else {}),
        "pin_reason": BUILD_PIN,
        "priority": fleet.PRIORITY,
        "priority_reason": f"NRESE's binary for DMW's deploy archive at pin {pin[:7]}",
        "est_min": ESTIMATE_MINUTES,
        "step_deadline_min": DEADLINES.run_minutes,
        "start_deadline_min": DEADLINES.start_minutes,
        "steps": [step],
        "requires": {
            "os": "linux",
            "hosts": [BUILD_HOST],
            "has": sorted(fleet.CAPABILITIES[need] for need in needs),
            "cores": ask.cores,
            "ram_gb": holding(ask.ram_gb, [NRESE_COPY]),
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
    parts = _fetched(cli, job_id, pin, recorded, commit)
    kept = _kept(pin, parts)
    keep_recent(pin)
    if recorded is None:
        _say(f'Record sha256 = "{hashlib.sha256(parts[BINARY]).hexdigest()}" beside the pin.')
    print(kept)  # noqa: T201 - a command's answer
    return 0


def _fetched(
    cli: str, job_id: str, pin: str, recorded: str | None, commit: str
) -> dict[str, bytes]:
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
        return verified(found.parent, pin, recorded, of=commit[:12])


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
    try:
        recorded = json.loads(made_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        recorded = []  # no record, or a cut one: nothing is known made, so nothing is removed
    made = [each for each in recorded if isinstance(each, str) and PIN_FORM.fullmatch(each)]
    made = [*(each for each in made if each != pin), pin]
    for old in made[:-KEPT_PINS]:
        shutil.rmtree(store / old, ignore_errors=True)
    writing = made_file.with_name(f"{MADE_FILE}.partial")
    writing.write_text(json.dumps(made[-KEPT_PINS:]) + "\n", encoding="utf-8")  # noqa: TID251
    writing.replace(made_file)


def _say(text: str) -> None:
    print(text, file=sys.stderr, flush=True)  # noqa: T201 - a command's answer


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    submitted = commands.add_parser("submit", help="build a commit's pin as a fleet job, kept here")
    submitted.add_argument("commit", nargs="?", default="HEAD")
    commands.add_parser("collect", help="the fleet job's step: the artefact into its results")
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "collect":
            out = Path(os.environ["FLEET_OUT"]) / "nrese"
            out.mkdir(parents=True, exist_ok=True)
            collect(out)
            return 0
        return submit(arguments.commit)
    except GateError as error:
        _say(str(error))
        return 1


if __name__ == "__main__":
    sys.exit(main())
