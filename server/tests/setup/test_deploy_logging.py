"""An installation's logs outlive a deploy (docs/deploy.md, D-10)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Final

import pytest

REPOSITORY: Final = Path(__file__).resolve().parents[3]

FRONT_SERVICES: Final = {
    "compose.caddy.yml": ("server", "web", "caddy"),
    "compose.host-proxy.yml": ("server", "web"),
}


# Spec (live, 30 Nov): a deploy recreates the server's and web's containers, and Docker's default
# log file goes with them, so a problem report's reference could no longer be traced. Under
# either front, those services and Caddy log to the host's journal, which keeps them. It renders
# through the Docker CLI, so it runs in the gate's service stage, not the static one.
@pytest.mark.mongo_integration
@pytest.mark.parametrize("front", sorted(FRONT_SERVICES))
def test_an_installations_server_web_and_caddy_log_to_the_hosts_journal(
    tmp_path: Path, front: str
) -> None:
    files = ("compose.yaml", "compose.production.yml", front)
    for name in files:
        (tmp_path / name).write_text((REPOSITORY / name).read_text(encoding="utf-8"), "utf-8")
    empty_env = tmp_path / "deploy.env"
    empty_env.write_text(
        "DEPLOY_DOMAIN=dmw.example\nDEPLOY_TLS=internal\nDEPLOY_WEB_ADDRESS=127.0.0.1:3012\n",
        encoding="utf-8",
    )
    docker = shutil.which("docker")
    assert docker is not None, "Docker Compose renders the installation's files"
    command = [docker, "compose", "--env-file", str(empty_env)]
    for name in files:
        command.extend(["-f", name])
    rendered = subprocess.run(  # noqa: S603 - fixed Compose config invocation, no containers
        [*command, "config", "--no-env-resolution", "--format", "json"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    services = json.loads(rendered.stdout)["services"]

    for name in FRONT_SERVICES[front]:
        assert services[name].get("logging", {}).get("driver") == "journald", name
