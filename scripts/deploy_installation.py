"""A server installation as the deploy scripts see it (docs/deploy.md): its folder, the front
that ends https, and the compose command line every recipe runs.

The installation's folder (DEPLOY_DIRECTORY, default .local/deploy, which Git ignores) holds
everything that is not in the repository:

    deploy.env              the compose files' variables and the front; no secrets
    mongo.env, mongot.env   MongoDB's users and the replica set's key (compose.yaml's format)
    server/                 mounted read-only into the server container at /run/secrets/dmw:
      dmw.toml              the server's configuration (from deploy/dmw.toml)
      vault-kek             the vault's key-encryption key
      github-app.pem, github-client-secret   optional: the GitHub App's files
    connector-releases/     the connector releases the server offers
    project-files/          files a project's settings name
    backups/                what `deploy_setup.py backup` writes: one <UTC time>/ each, holding
                            mongo.archive.gz and server-data.tar.gz (BACKUP_*)
    retention.toml          optional: how many backups, code folders and archives stay
    deploy.lock             held while the installation's code or backups change

The front is the installation's choice, recorded in deploy.env: Caddy on 80 and 443
(compose.caddy.yml), or the host's own proxy, which forwards to `web` on a loopback address
(compose.host-proxy.yml). Standard library only.
"""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

from local_settings import read_environment_file

REPOSITORY_ROOT: Final = Path(__file__).resolve().parent.parent
DEFAULT_DIRECTORY: Final = REPOSITORY_ROOT / ".local" / "deploy"
COMPOSE_FILES: Final = ("compose.yaml", "compose.production.yml")
BACKUP_NAME_FORMAT: Final = "%Y%m%dT%H%M%SZ"
"""A backup's folder name: the UTC time it began."""
BACKUP_NAME_PATTERN: Final = re.compile(r"[0-9]{8}T[0-9]{6}Z")
MONGO_ARCHIVE: Final = "mongo.archive.gz"
SERVER_DATA_ARCHIVE: Final = "server-data.tar.gz"
BACKUP_FILES: Final = (MONGO_ARCHIVE, SERVER_DATA_ARCHIVE)
"""What `restore` reads; a backup without both cannot be restored."""


class Front(StrEnum):
    """What ends https in front of `web` (deploy.env's DEPLOY_FRONT)."""

    CADDY = "caddy"
    """Caddy on 80 and 443, with its own certificates."""
    HOST_PROXY = "host-proxy"
    """The host's own proxy (nginx with certbot, say), forwarding to `web` on loopback."""


FRONT_FILES: Final = {Front.CADDY: "compose.caddy.yml", Front.HOST_PROXY: "compose.host-proxy.yml"}


@dataclass(frozen=True)
class Installation:
    directory: Path

    @property
    def environment_file(self) -> Path:
        return self.directory / "deploy.env"

    @property
    def server_directory(self) -> Path:
        return self.directory / "server"

    @property
    def server_configuration(self) -> Path:
        return self.server_directory / "dmw.toml"

    @property
    def backups_directory(self) -> Path:
        return self.directory / "backups"

    @property
    def lock_file(self) -> Path:
        """Held while the installation's code or backups change: by the update, by retention."""
        return self.directory / "deploy.lock"

    @property
    def mongo_environment(self) -> Path:
        return self.directory / "mongo.env"

    @property
    def mongot_environment(self) -> Path:
        return self.directory / "mongot.env"

    def variables(self) -> dict[str, str]:
        return read_environment_file(self.environment_file)

    def front(self) -> Front:
        """The installation's front; Caddy for one written before the choice existed."""
        return Front(self.variables().get("DEPLOY_FRONT", Front.CADDY))

    def compose(self, root: Path = REPOSITORY_ROOT) -> list[str]:
        """The compose command line, with the compose files (and so the images' build contexts)
        of the tree at `root`: this checkout, or a commit's files a rehearsal stages."""
        command = ["docker", "compose", "--env-file", str(self.environment_file)]
        for name in (*COMPOSE_FILES, FRONT_FILES[self.front()]):
            command += ["--file", str(root / name)]
        return command

    def origin(self) -> str:
        variables = self.variables()
        port = variables.get("DEPLOY_HTTPS_PORT", "443")
        return f"https://{variables['DEPLOY_DOMAIN']}" + ("" if port == "443" else f":{port}")


def loopback_address_problem(address: str) -> str | None:
    """Why `web` must not be published at `address`, or None for a loopback `host:port` such
    as 127.0.0.1:3012 or [::1]:3012. Anything else would let the network reach `web` without
    the host's proxy, its TLS and its X-Forwarded-For."""
    host, separator, port = address.rpartition(":")
    try:
        loopback = ipaddress.ip_address(host.removeprefix("[").removesuffix("]")).is_loopback
    except ValueError:
        loopback = False
    if not separator or not loopback:
        return f"{address!r} is not a loopback address such as 127.0.0.1:3012"
    if not port.isdigit() or not 1 <= int(port) <= 65535:
        return f"{address!r} has no port between 1 and 65535"
    return None
