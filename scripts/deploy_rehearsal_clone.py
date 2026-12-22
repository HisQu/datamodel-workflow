"""`just deploy-rehearse --clean-clone`: README.md's "Try it out" on Path B, as a stranger runs it
(scripts/deploy_rehearse.py, docs/deploy.md D-12).

In a folder beside the job's checkout, the commit's files as a clone holds them, then README's
commands as they are, each timed: `just configure-local docker`, `just up`, the first
administrator with `just setup-token`'s token (what the app's setup page sends), and
`just seed-example-register <email> demo --password-stdin`. Then the server's readiness, the
web app's page, and what the seeded project holds (results/seen/). The commands get the job's
own compose project, the rehearsal's labels and caps (COMPOSE_FILE) and a free loopback port
through the environment alone. The stack goes on every way out (RehearsalStack.finish); no
secret reaches a log.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Final

import deploy_installation
from deploy_rehearsal_stack import FLEET_JOB_LABEL, RehearsalStack, overrides
from docker_command import run_docker
from gate_runner.common import tool
from gate_runner.snapshot import commit_files
from sandbox_runner import SandboxError, accounts
from sandbox_runner.stack import free_port, own_environment

if TYPE_CHECKING:
    from collections.abc import Mapping

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
ADMINISTRATOR: Final = ("ada.curator@example.invalid", "Ada Curator")
EXAMPLE_PROJECT: Final = "demo"
# What a person finds in the seeded project, read as its administrator (README step 4's answer).
SEEN: Final[Mapping[str, str]] = {
    "workflows": "/projects/{id}/content/workflows",
    "change-sets": "/projects/{id}/content/change-sets",
    "threads": "/projects/{id}/threads",
    "datasets": "/projects/{id}/datasets",
    "extractions": "/projects/{id}/knowledge-data/extractions",
    "corpora": "/projects/{id}/corpora",
}


def try_it(commit: str, folder: Path, results: Path, summary: dict[str, object]) -> str:
    """README's Path B on `commit`'s files in `folder`; the stack gone on every way out."""
    logs = results / "logs"
    checkout = commit_files(REPOSITORY_ROOT, commit, folder / "dmw-v2")
    stack = RehearsalStack(deploy_installation.Installation(folder / "install"), logs, (0, 0))
    port = free_port()
    project = re.sub(r"[^a-z0-9-]", "-", f"dmw-clone-{os.environ['FLEET_JOB']}".lower())
    environment = {**own_environment(), "LOCAL_DOCKER_WEB_PORT": str(port)}
    seconds: dict[str, int] = {}
    summary["command_seconds"] = seconds

    def just(step: str, *argv: str, stdin: str | None = None) -> None:
        started = time.monotonic()
        with (logs / f"{step}.log").open("w", encoding="utf-8") as log:
            ran = subprocess.run(  # noqa: S603 - README's commands, no shell
                [tool("just"), *argv], cwd=checkout, env=environment, input=stdin, text=True,
                stdout=log, stderr=subprocess.STDOUT, check=False,
            )  # fmt: skip
        seconds[step] = round(time.monotonic() - started)
        if ran.returncode != 0:
            message = f"`just {argv[0]}` failed (exit {ran.returncode}); see logs/{step}.log"
            raise SandboxError(message)

    try:
        just("configure", "configure-local", "docker")
        compose = ["docker", "compose", "--project-directory", str(checkout), "-p", project]
        base = [*compose, "--file", str(checkout / "compose.yaml")]
        web = {"web": [f"127.0.0.1:{port}:8080"]}
        override = overrides(base, checkout, web)
        # From here the end downs this project, whatever `up` started.
        stack.compose = [*base, "--file", str(override)]
        environment |= {"COMPOSE_PROJECT_NAME": project, "COMPOSE_FILE": f"compose.yaml:{override}"}
        just("up", "up")
        _all_labelled(project)
        origin = f"http://127.0.0.1:{port}"
        administrator = _first_administrator(origin, checkout, environment, seconds)
        password = f"{administrator.password}\n"
        seed = ("seed-example-register", administrator.email, EXAMPLE_PROJECT, "--password-stdin")
        just("seed", *seed, stdin=password)
        summary["seen"] = _seen(origin, administrator, results / "seen")
    finally:
        stack.finish(summary)
    return "passed"


def _all_labelled(project: str) -> None:
    """Every container of the project carries the job's label, so the end and the fleet's sweep
    find them: COMPOSE_FILE reached compose."""
    listed = ["docker", "ps", "-a", "--filter", f"label=com.docker.compose.project={project}"]
    format_ = ["--format", f'{{{{.Names}}}} {{{{.Label "{FLEET_JOB_LABEL}"}}}}']
    lines = run_docker([*listed, *format_]).stdout.splitlines()
    unlabelled = [line.strip() for line in lines if " " not in line.strip()]
    if unlabelled:
        message = f"containers without the job's label: {', '.join(unlabelled)}"
        raise SandboxError(message)


def _first_administrator(
    origin: str, checkout: Path, environment: dict[str, str], seconds: dict[str, int]
) -> accounts.Account:
    """README step 1: `just setup-token`'s token (captured, never logged) and the setup page's
    request."""
    started = time.monotonic()
    printed = subprocess.run(  # noqa: S603 - README's command, no shell
        [tool("just"), "setup-token"],
        cwd=checkout,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = printed.stdout.split()
    if printed.returncode != 0 or not lines:
        message = f"`just setup-token` failed (exit {printed.returncode})"
        raise SandboxError(message)
    email, name = ADMINISTRATOR
    administrator = accounts.Account(email, name, f"Fictional-{secrets.token_hex(8)}-Walk!")
    body = {
        "setup_token": lines[-1],
        "email": email,
        "password": administrator.password,
        "display_name": name,
    }
    accounts.api(origin, "POST", "/accounts/first-administrator", body)
    seconds["administrator"] = round(time.monotonic() - started)
    return administrator


def _seen(origin: str, administrator: accounts.Account, folder: Path) -> dict[str, object]:
    """The server ready, the web app's page, and the seeded project's contents (raw JSON in
    `folder`): what a person finds there with no connector."""
    with urllib.request.urlopen(f"{origin}/api/health/ready", timeout=30) as ready:  # noqa: S310
        ready_status = ready.status
    with urllib.request.urlopen(f"{origin}/", timeout=30) as page:  # noqa: S310
        page_status, page_text = page.status, page.read().decode("utf-8", "replace")
    token = accounts.session_token(origin, administrator)
    projects = accounts.api(origin, "GET", "/projects", token=token)
    folder.mkdir(parents=True)
    (folder / "projects.json").write_text(json.dumps(projects, indent=2), encoding="utf-8")  # noqa: TID251
    ids = [project["id"] for project in _items(projects) if project.get("name") == EXAMPLE_PROJECT]
    if not ids:
        message = (
            f"no project {EXAMPLE_PROJECT!r} after `just seed-example-register`; "
            "see seen/projects.json"
        )
        raise SandboxError(message)
    counts: dict[str, object] = {}
    for name, path in SEEN.items():
        answer = accounts.api(origin, "GET", path.format(id=ids[0]), token=token)
        (folder / f"{name}.json").write_text(json.dumps(answer, indent=2), encoding="utf-8")  # noqa: TID251
        counts[name] = len(_items(answer))
    app = "<html" in page_text.lower()
    return {"ready": ready_status, "web": page_status, "web_is_the_app": app, **counts}


def _items(answer: object) -> list[dict[str, object]]:
    """The listed objects of an API answer: the answer itself, or its one list field (`items`,
    `workflows`, ...); none when it has no single one."""
    listed: object = answer
    if isinstance(answer, dict):
        lists = [value for value in answer.values() if isinstance(value, list)]
        listed = lists[0] if len(lists) == 1 else None
    return [item for item in listed if isinstance(item, dict)] if isinstance(listed, list) else []


def body(commit: str, results: Path, summary: dict[str, object]) -> str:
    """The step's body: `try_it` in a folder the step removes on its way out, inside the job's
    checkout, which the fleet removes too when a kill skips that."""
    with tempfile.TemporaryDirectory(dir=REPOSITORY_ROOT, prefix=".clean-clone-") as work:
        return try_it(commit, Path(work), results, summary)
