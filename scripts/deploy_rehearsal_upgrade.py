"""A deploy rehearsal's proof on OLD's data (scripts/deploy_rehearse.py, docs/deploy.md D-12):
the world staged on OLD's stack and OLD's restart that leaves its library offers, then the
commit's stack checked on those volumes: its `recover` rewrote every older Thread and turn
record, each staged Run's list line equals its overview, every person staged signs in, and the
staged library, imports, search and merge rules moved (each in its own deploy_rehearsal_*
module). Each check's line goes to the job's log and logs/check.log. Fictional data only;
standard library only, as the deploy scripts."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import deploy_rehearsal_imports as imports
import deploy_rehearsal_library as library
import deploy_rehearsal_rules as rules
import deploy_rehearsal_search as search
import deploy_rehearsal_world as world
import deploy_setup
from gate_runner.common import run, tool
from sandbox_runner import SandboxError, accounts, seeds
from sandbox_runner.stack import own_environment

if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable
    from pathlib import Path

    import deploy_installation
    from deploy_rehearsal_stack import RehearsalStack

CHECK_LOG: Final = "check.log"


def _say(text: str) -> None:
    print(text, flush=True)  # noqa: T201 - a check's line, the job's log


@dataclass(frozen=True, slots=True)
class StoredBefore:
    """What OLD's stack stored before it stopped: its Thread and turn records by kind and shape,
    and its merge rules' records (deploy_rehearsal_rules)."""

    shapes: dict[str, dict[int, int]]
    rule_records: int


def staged_on_old(
    stack: RehearsalStack,
    arguments: argparse.Namespace,
    old: Path,
    results: Path,
    summary: dict[str, object],
) -> StoredBefore:
    """OLD's stack up, the world staged on it and, for the default world, its restart and the
    search, imports and rules staged; what it stored, counted; then OLD down, its volumes kept."""
    installation, name = stack.installation, arguments.from_commit[:12]
    summary["old"] = stack.up(old)
    certificate = stack.trust_caddy(results)
    stage_world(installation, arguments.stage, old, results, certificate)
    if arguments.stage is None:
        summary["old_restart"] = offered_on_restart(stack, old, arguments, results)
        found = search.stage(installation.origin(), results / "seed")
        checked(results, f"{name} {found}")
        pinned = imports.stage(installation.origin(), results / "seed")
        checked(results, f"{name} imports {pinned}")
        rules.stage(installation.origin(), results / "seed")
    shapes: dict[str, dict[int, int]] = {}
    for kind in world.STORED_KINDS:
        shapes[kind.label] = stored = world.stored_shapes(stack.compose, kind)
        checked(results, f"{name} stored {by_shape(stored, kind)}")
    summary["stored_before"] = shapes
    records = rules.records(stack.compose)
    if stack.down("old-down", volumes=False) != 0:
        message = "the old stack didn't stop; see logs/old-down.log"
        raise SandboxError(message)
    return StoredBefore(shapes, records)


def checked_on_new(  # noqa: PLR0913 - the stack, its tree, the commit, OLD's counts, where to
    stack: RehearsalStack,
    new: Path,
    commit: str,
    before: StoredBefore,
    results: Path,
    *,
    summary: dict[str, object],
) -> None:
    """The commit's stack on OLD's data, checked (upgraded), and its merge rules (rules_moved):
    the summary's `upgrade` and, when rules were staged, `rules`, each kept as it is found."""
    summary["upgrade"] = upgraded(stack, commit, before.shapes, results)
    if rules.staged(results / "seed"):
        summary["rules"] = rules_moved(stack, new, commit, before.rule_records, results)


def stage_world(
    installation: deploy_installation.Installation,
    module: str | None,
    files: Path,
    results: Path,
    certificate: Path,
) -> None:
    """A world on the old stack, its people in results/seed/accounts.json: the old commit's own
    `staged-over-api:` world (seeds.StagedSeed's contract), or else deploy_rehearsal_world's."""
    seed_files = results / "seed"
    seed_files.mkdir()
    origin, token = installation.origin(), deploy_setup.setup_token(installation)
    if module is None:
        world.stage(origin, token, seed_files)
        return
    run([tool("uv"), "sync", "--directory", "server", "--locked"], files)
    staged = seeds.StagedSeed(name=f"staged-over-api:{module}", module=module, over_api=True)
    environment = {
        **own_environment(),
        "SANDBOX_ORIGIN": origin,
        "SANDBOX_SETUP_TOKEN": token,
        seeds.SEED_OUT_VARIABLE: str(seed_files),
        # The world's requests trust Caddy's authority alone; nothing else is asked of it.
        "SSL_CERT_FILE": str(certificate),
    }
    seeds.run_seed_command(staged.command, files, results / "logs", environment, None)
    if not (seed_files / seeds.ACCOUNTS_FILE).is_file():
        message = f"{module} wrote no {seeds.ACCOUNTS_FILE}; see logs/seed.log"
        raise SandboxError(message)


def offered_on_restart(
    stack: RehearsalStack, old: Path, arguments: argparse.Namespace, results: Path
) -> object:
    """The DMW library's projects staged on OLD, and OLD's next start, which leaves its offers
    in them as its release does (deploy_rehearsal_library)."""
    seed_files = results / "seed"
    library.stage(stack.installation.origin(), seed_files)
    if stack.down("old-restart-down", volumes=False) != 0:
        message = "the old stack didn't stop for its restart; see logs/old-restart-down.log"
        raise SandboxError(message)
    restarted = stack.up(old)
    stack.trust_caddy(results)
    for line in library.offered(stack.installation.origin(), seed_files):
        checked(results, f"{arguments.from_commit[:12]} library {line}")
    return restarted


def upgraded(
    stack: RehearsalStack, commit: str, stored_before: dict[str, dict[int, int]], results: Path
) -> dict[str, object]:
    """The commit's stack on OLD's data: its `recover` wrote in its shape every Thread and turn
    record OLD stored in an older one and left none there, each staged Run's list line equals
    its overview, every person staged signs in, and each project staged for the DMW library
    pins its latest version with no offer waiting (deploy_rehearsal_library), and the staged
    records upload's connection moved to the import offered now (deploy_rehearsal_imports).
    First, searches of OLD's corpus answer at once, within a bound (deploy_rehearsal_search)."""
    seed_files, origin = results / "seed", stack.installation.origin()
    searched = _staged_checks(results, commit, origin, search=(search.staged, search.answered))
    upgrades = {
        kind.label: _written(stack, commit, kind, stored_before[kind.label], results)
        for kind in world.STORED_KINDS
    }
    runs = world.read_back(origin, seed_files) if (seed_files / world.RUNS_FILE).is_file() else []
    listed = ", ".join(runs) or "none staged"
    checked(results, f"each Run's list line equals its overview: {listed}")
    signed = signed_in(stack.installation, seed_files)
    checked(results, f"signed in: {', '.join(signed)}")
    after = _staged_checks(results, commit, origin, library=(library.staged, library.applied))
    after |= _staged_checks(results, commit, origin, imports=(imports.staged, imports.moved))
    return {**upgrades, **searched, "runs": runs, "signed_in": signed, **after}


type _Check = tuple[Callable[[Path], bool], Callable[[str, Path], list[str]]]


def _staged_checks(results: Path, commit: str, origin: str, **checks: _Check) -> dict[str, object]:
    """Each staged world's check on the commit's stack by its label, lines in check.log."""
    found: dict[str, object] = {}
    for label, (staged, check) in checks.items():
        found[label] = lines = check(origin, results / "seed") if staged(results / "seed") else []
        for line in lines:
            checked(results, f"{commit[:12]} {label} {line}")
    return found


def rules_moved(
    stack: RehearsalStack, new: Path, commit: str, records_before: int, results: Path
) -> list[str]:
    """The merge rules' new defaults reached every project nobody set by hand, and a second
    start of the commit's stack moves none (deploy_rehearsal_rules)."""
    seed_files, origin = results / "seed", stack.installation.origin()
    lines = rules.applied(stack.compose, origin, seed_files, records_before)
    records_after = rules.records(stack.compose)
    if stack.down("new-restart-down", volumes=False) != 0:
        message = "the commit's stack didn't stop for a second start; see logs/new-restart-down.log"
        raise SandboxError(message)
    stack.up(new)
    stack.trust_caddy(results)
    lines.append(rules.started_again(stack.compose, origin, seed_files, records_after))
    for line in lines:
        checked(results, f"{commit[:12]} rules {line}")
    return lines


def _written(
    stack: RehearsalStack,
    commit: str,
    kind: world.StoredKind,
    stored_before: dict[int, int],
    results: Path,
) -> dict[str, object]:
    """`recover` wrote in its shape every record of `kind` OLD stored in an older one, and
    left none there."""
    recovered, name = world.recovered(stack.compose, kind), commit[:12]
    shape = recovered.shape
    written = f"{recovered.written} {kind.label} written in shape {shape}"
    checked(results, f"{name}'s recover: {written}")
    older = sum(records for stored, records in stored_before.items() if stored < shape)
    stored_after = world.stored_shapes(stack.compose, kind)
    left = sum(records for stored, records in stored_after.items() if stored < shape)
    checked(results, f"{name} stored {by_shape(stored_after, kind)}, {left} in an older shape")
    if recovered.written != older or left:
        message = (
            f"recover wrote {recovered.written} of the {older} {kind.label} stored in a shape "
            f"older than {shape}, and left {left} in one"
        )
        raise SandboxError(message)
    return {"written": recovered.written, "shape": shape, "stored_after": stored_after}


def by_shape(stored: dict[int, int], kind: world.StoredKind) -> str:
    shapes = ", ".join(f"{records} in shape {shape}" for shape, records in stored.items())
    return f"{sum(stored.values())} {kind.label} ({shapes or 'none'})"


def checked(results: Path, line: str) -> None:
    """One line of the upgrade's check, in the job's log and in logs/check.log."""
    _say(f"CHECK {line}")
    with (results / "logs" / CHECK_LOG).open("a", encoding="utf-8") as log:
        log.write(line + "\n")


def signed_in(installation: deploy_installation.Installation, seed_files: Path) -> list[str]:
    """Every person staged on the old stack, signed in on the new one; their roles."""
    people = json.loads((seed_files / seeds.ACCOUNTS_FILE).read_text(encoding="utf-8"))
    for role, person in people.items():
        account = accounts.Account(person["email"], person["name"], person["password"])
        try:
            accounts.session_token(installation.origin(), account)
        except SandboxError as error:
            message = f"{role}, staged on the old stack, can't sign in on the new one: {error}"
            raise SandboxError(message) from error
    return sorted(people)
