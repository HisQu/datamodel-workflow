"""Start the local Docker stack and initialise Vault on every supported OS.

This script is deliberately the only orchestration entry point for the local
BYOK stack. Docker Compose runs the services; Python performs the small amount
of first-run Vault setup that cannot live in a declarative Compose file.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

from byok_security import protect_local_secret, protect_secret_directory


ROOT = Path(__file__).resolve().parents[1]
COMPOSE = [
    "docker",
    "compose",
    "-f",
    "docker-compose.yml",
    "-f",
    "docker-compose.byok.yml",
]
ENV_FILE = ROOT / ".env"
SECRETS_DIRECTORY = ROOT / ".secrets"
UNSEAL_KEY_PATH = SECRETS_DIRECTORY / "vault-unseal-key"
VAULT_TOKEN_PATH = SECRETS_DIRECTORY / "dmw_vault_token"
VAULT_TLS_COMMAND = (
    "export VAULT_ADDR=https://127.0.0.1:8200 "
    "VAULT_CACERT=/run/secrets/vault_ca_cert; "
)
APPLICATION_URL = "http://localhost:3002"


def run(
    command: list[str],
    *,
    check: bool = True,
    input_text: str | None = None,
    capture_output: bool = False,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        check=check,
        input=input_text,
        text=True,
        capture_output=capture_output,
        env=env,
    )


def vault_command(
    command: str,
    *,
    token: str | None = None,
    container_env: dict[str, str] | None = None,
    input_text: str | None = None,
    capture_output: bool = False,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    args = [*COMPOSE, "exec", "-T"]
    if token:
        args.extend(["-e", f"VAULT_TOKEN={token}"])
    for name, value in (container_env or {}).items():
        args.extend(["-e", f"{name}={value}"])
    args.extend(["vault", "sh", "-lc", f"{VAULT_TLS_COMMAND}{command}"])
    return run(
        args,
        check=check,
        input_text=input_text,
        capture_output=capture_output,
    )


def get_vault_status() -> dict[str, object] | None:
    """Return status once Vault listens; status code 2 only means sealed."""
    result = vault_command(
        "vault status -format=json",
        check=False,
        capture_output=True,
    )
    if result.returncode not in (0, 2) or not result.stdout:
        return None
    try:
        status = json.loads(result.stdout)
    except json.JSONDecodeError:
        return None
    return status if isinstance(status, dict) else None


def wait_for_vault() -> dict[str, object]:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if status := get_vault_status():
            return status
        time.sleep(1)
    raise RuntimeError("The local encryption service did not become ready in time.")


def ensure_mongo_uri() -> None:
    """The stack uses the existing MongoDB configured in .env; fail early if unset."""
    values = dotenv_values(ENV_FILE) if ENV_FILE.is_file() else {}
    mongo_uri = (values.get("MONGO_URI") or os.getenv("MONGO_URI") or "").strip()
    if not mongo_uri:
        raise RuntimeError(
            "MONGO_URI is not set. Copy .env.example to .env and point MONGO_URI "
            "at your running MongoDB (server or localhost)."
        )
    try:
        host = urlsplit(mongo_uri).hostname or ""
    except ValueError:
        host = ""
    if host in {"localhost", "127.0.0.1", "::1"}:
        print(
            "Note: MONGO_URI points to localhost. Inside the backend container this "
            "is the container itself; use host.docker.internal instead for a "
            "MongoDB running on this machine (it must listen on a host interface "
            "reachable from Docker).",
            file=sys.stderr,
        )


# Files bind-mounted into containers must be readable by the container user.
CONTAINER_SECRET_PATHS = (
    VAULT_TOKEN_PATH,
    SECRETS_DIRECTORY / "vault" / "ca.crt",
    SECRETS_DIRECTORY / "vault" / "server.crt",
    SECRETS_DIRECTORY / "vault" / "server.key",
)
HOST_ONLY_SECRET_PATHS = (SECRETS_DIRECTORY / "vault" / "ca.key",)


def ensure_local_secrets() -> None:
    required_paths = (*CONTAINER_SECRET_PATHS, *HOST_ONLY_SECRET_PATHS)
    if any(not path.is_file() for path in required_paths):
        print("Preparing the local encrypted key store...")
        run([sys.executable, "scripts/setup_byok_secrets.py"])
    protect_secret_directory(SECRETS_DIRECTORY)
    protect_secret_directory(SECRETS_DIRECTORY / "vault")
    for path in CONTAINER_SECRET_PATHS:
        protect_local_secret(path, container_readable=True)
    for path in HOST_ONLY_SECRET_PATHS:
        protect_local_secret(path)
    if UNSEAL_KEY_PATH.is_file():
        protect_local_secret(UNSEAL_KEY_PATH)


def write_secret(path: Path, value: str, *, container_readable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")
    protect_local_secret(path, container_readable=container_readable)


def ensure_vault_transit() -> None:
    status = wait_for_vault()
    root_token: str | None = None
    try:
        if not status.get("initialized"):
            print("Setting up the local encryption service for the first time...")
            initialization = vault_command(
                "vault operator init -key-shares=1 -key-threshold=1 -format=json",
                capture_output=True,
            )
            try:
                init = json.loads(initialization.stdout)
                root_token = str(init["root_token"])
                unseal_key = str(init["unseal_keys_b64"][0])
            except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
                raise RuntimeError("Vault initialisation returned an invalid response.") from exc
            write_secret(UNSEAL_KEY_PATH, unseal_key)
            status = wait_for_vault()

        if status.get("sealed"):
            if not UNSEAL_KEY_PATH.is_file():
                raise RuntimeError(
                    "The local encryption service is sealed but its recovery file is "
                    "missing. Restore .secrets/vault-unseal-key from the machine backup."
                )
            unseal_key = UNSEAL_KEY_PATH.read_text(encoding="utf-8").strip()
            vault_command(
                "vault operator unseal \"$VAULT_UNSEAL_KEY\"",
                container_env={"VAULT_UNSEAL_KEY": unseal_key},
            )
            status = wait_for_vault()

        if root_token:
            vault_command(
                "vault secrets enable transit && "
                "vault write -f transit/keys/dmw-user-secrets",
                token=root_token,
            )
            policy = (
                'path "transit/encrypt/dmw-user-secrets" { capabilities = ["update"] }\n'
                'path "transit/decrypt/dmw-user-secrets" { capabilities = ["update"] }\n'
            )
            vault_command(
                "vault policy write dmw-user-secrets -",
                token=root_token,
                input_text=policy,
            )
            service_token = vault_command(
                "vault token create -policy=dmw-user-secrets "
                "-orphan -format=json",
                token=root_token,
                capture_output=True,
            )
            try:
                token = str(json.loads(service_token.stdout)["auth"]["client_token"])
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                raise RuntimeError("Vault did not return an application token.") from exc
            write_secret(VAULT_TOKEN_PATH, token, container_readable=True)
        elif (
            not VAULT_TOKEN_PATH.is_file()
            or VAULT_TOKEN_PATH.read_text(encoding="utf-8").strip()
            == "replace-after-vault-initialization"
        ):
            raise RuntimeError(
                "The local encryption service has no application token. Restore "
                ".secrets/dmw_vault_token from backup or ask the local administrator "
                "to reinitialize Vault."
            )
    finally:
        # Do not retain the bootstrap credential longer than the first-run setup.
        root_token = None


def get_github_build_token() -> str | None:
    """Read an existing Git credential only for this BuildKit invocation."""
    if existing_token := os.getenv("GITHUB_BUILD_TOKEN"):
        return existing_token
    result = run(
        ["git", "credential", "fill"],
        check=False,
        input_text="protocol=https\nhost=github.com\n\n",
        capture_output=True,
    )
    if result.returncode:
        return None
    for line in result.stdout.splitlines():
        if line.startswith("password="):
            return line.removeprefix("password=")
    return None


def main() -> None:
    ensure_mongo_uri()
    ensure_local_secrets()
    run([*COMPOSE, "up", "-d", "vault"])
    ensure_vault_transit()

    build_token = get_github_build_token()
    build_env = os.environ.copy()
    # Compose expects this BuildKit secret to exist. An empty value still lets
    # public dependencies build; private dependencies then report their normal
    # Git authentication error instead of requiring a platform-specific setup.
    build_env["GITHUB_BUILD_TOKEN"] = build_token or ""
    try:
        # --remove-orphans drops the former bundled MongoDB container of older
        # local setups; its data volume is left untouched.
        run([*COMPOSE, "up", "-d", "--build", "--remove-orphans"], env=build_env)
    finally:
        build_env.pop("GITHUB_BUILD_TOKEN", None)
        build_token = None

    print(f"Application available at {APPLICATION_URL}")
    if os.getenv("DMW_OPEN_BROWSER", "true").lower() == "true":
        webbrowser.open(APPLICATION_URL)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
