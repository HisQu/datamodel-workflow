"""The way back in a deploy rehearsal (scripts/deploy_rehearse.py, docs/deploy.md D-12; issue
#311, design-migration-runner.md section 7): can OLD, the release a deploy keeps for a rollback,
read what the commit wrote?

After the commit's stack passed on OLD's data, it writes once more: Ada stages Runs of every kind
again (deploy_rehearsal_world.journey). It stops with its volumes kept, and OLD's stack starts on
them. OLD then reads what both releases wrote, needing no newer feature:
- each staged Run's list line equals its overview;
- every person staged signs in;
- each library project's pages answer. Only reads: OLD offers no newer library.
Then the commit's stack starts again, so the job ends, or holds, on the commit's stack.

The verdict is `way_back` in summary.json and lines in logs/check.log. It fails nothing: until
a release has to declare what an older one cannot read (OD-2), failing on it could stop every
deploy over a break nobody declared. Deploy acceptance reads it. Only a stack that doesn't stop,
or a commit's stack that doesn't come back, fails the job. Fictional data only; standard library
only, as the deploy scripts."""

from __future__ import annotations

import http.client
import time
from functools import partial
from typing import TYPE_CHECKING, Final

import deploy_rehearsal_library as library
import deploy_rehearsal_world as world
from deploy_rehearsal_upgrade import checked, signed_in
from docker_command import DockerUnanswered
from sandbox_runner import SandboxError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from deploy_rehearsal_stack import RehearsalStack

NOT_RUN: Final = "not run: OLD's own --stage world stages no Runs of the default world"
# What an older release can fail with while it reads: an answer that is an error, one cut short,
# or no JSON.
_READ_ERRORS: Final = (SandboxError, http.client.HTTPException, ValueError)


def proven(  # noqa: PLR0913 - the stack, its two trees, OLD's commit, the results, the world
    stack: RehearsalStack,
    old: Path,
    new: Path,
    old_commit: str,
    results: Path,
    *,
    default_world: bool,
) -> dict[str, object]:
    """The way back from the commit's stack to OLD's, as summary.json's `way_back`: `to` OLD,
    `reads` true or the failing reads, and the `seconds` each part took."""
    if not default_world:
        checked(results, f"way back to {old_commit[:12]}: {NOT_RUN}")
        return {"to": old_commit, "reads": NOT_RUN}
    seconds: dict[str, int] = {}
    failing = _timed(seconds, "journey", partial(_journey, stack, results))
    stack.keep_server_log("way-back-new-server")
    _stopped(stack, "way-back-new-down")
    failing += _timed(seconds, "old", partial(_old_reads, stack, old, old_commit, results))
    _stopped(stack, "way-back-old-down")
    started = time.monotonic()
    stack.up(new)
    stack.trust_caddy(results)
    seconds["new_again"] = round(time.monotonic() - started)
    for failed in failing:
        checked(results, f"way back to {old_commit[:12]}: FAILED {failed}")
    verdict = "reads" if not failing else f"{len(failing)} failing read(s)"
    checked(results, f"way back to {old_commit[:12]}: {verdict}")
    return {"to": old_commit, "reads": failing or True, "seconds": seconds}


def _journey(stack: RehearsalStack, results: Path) -> list[str]:
    """The commit's stack writes its own shapes; a failure is the way back's to report."""
    try:
        names = world.journey(stack.installation.origin(), results / "seed")
    except _READ_ERRORS as error:
        return [f"the commit's journey: {error}"]
    checked(results, f"the commit's journey staged Runs: {', '.join(names)}")
    return []


def _old_reads(stack: RehearsalStack, old: Path, old_commit: str, results: Path) -> list[str]:
    """OLD's stack on the commit's data and what it reads; the failing reads. A start that fails
    or never answers is one. Its server log goes to logs/way-back-old-server.log, read or not."""
    try:
        stack.up(old)
        stack.trust_caddy(results)
    except (SandboxError, DockerUnanswered) as error:
        stack.keep_server_log("way-back-old-server")
        return [f"{old_commit[:12]} didn't start on the commit's data: {error}"]
    seed_files, origin = results / "seed", stack.installation.origin()
    reads: dict[str, Callable[[], list[str]]] = {
        "Runs staged on OLD": partial(world.read_back, origin, seed_files),
        "Runs the commit staged": partial(world.read_back, origin, seed_files, world.JOURNEY_FILE),
        "signed in": partial(signed_in, stack.installation, seed_files),
    }
    if not (seed_files / world.JOURNEY_FILE).is_file():
        del reads["Runs the commit staged"]  # its journey failed, and says so
    if library.staged(seed_files):
        reads["library projects' pages"] = partial(library.pages_answer, origin, seed_files)
    failing: list[str] = []
    for label, read in reads.items():
        try:
            lines = read()
        except _READ_ERRORS as error:
            failing.append(f"{label}: {error}")
        else:
            checked(results, f"way back to {old_commit[:12]}: {label}: {', '.join(lines)}")
    stack.keep_server_log("way-back-old-server")
    return failing


def _timed(seconds: dict[str, int], part: str, step: Callable[[], list[str]]) -> list[str]:
    started = time.monotonic()
    try:
        return step()
    finally:
        seconds[part] = round(time.monotonic() - started)


def _stopped(stack: RehearsalStack, log: str) -> None:
    if stack.down(log, volumes=False) != 0:
        message = f"the stack didn't stop for the way back; see logs/{log}.log"
        raise SandboxError(message)
