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


ROOT = Path(__file__).resolve().parents[1]
COMPOSE = [
    "docker",
    "compose",
    "-f",
    "docker-compose.yml",
    "-f",
    "docker-compose.byok.yml",
]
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


def protect_local_secret(path: Path) -> None:
    """Restrict a secret to the current local user on each supported OS."""
    if os.name == "nt":
        identity = subprocess.run(
            ["whoami"], check=True, text=True, capture_output=True
        ).stdout.strip()
        subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", f"{identity}:(R,W)"],
            check=True,
            text=True,
            capture_output=True,
        )
    else:
        path.chmod(0o600)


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
    args.extend(["vault", "sh", "-lc", command])
    return run(
        args,
        check=check,
        input_text=input_text,
        capture_output=capture_output,
    )


def get_vault_status() -> dict[str, object] | None:
    """Return status once Vault listens; status code 2 only means sealed."""
    result = vault_command(
        f"{VAULT_TLS_COMMAND}vault status -format=json",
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


def ensure_local_secrets() -> None:
    required_paths = (
        SECRETS_DIRECTORY / "mongo_uri",
        SECRETS_DIRECTORY / "mongo_root_username",
        SECRETS_DIRECTORY / "mongo_root_password",
        SECRETS_DIRECTORY / "vault" / "ca.crt",
        SECRETS_DIRECTORY / "vault" / "server.crt",
        SECRETS_DIRECTORY / "vault" / "server.key",
    )
    if any(not path.is_file() for path in required_paths):
        print("Preparing the local encrypted key store...")
        run([sys.executable, "scripts/setup_byok_secrets.py"])
    for path in required_paths:
        protect_local_secret(path)


def write_secret(path: Path, value: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")
    protect_local_secret(path)


def ensure_vault_transit() -> None:
    status = wait_for_vault()
    root_token: str | None = None
    try:
        if not status.get("initialized"):
            print("Setting up the local encryption service for the first time...")
            initialization = vault_command(
                f"{VAULT_TLS_COMMAND}vault operator init "
                "-key-shares=1 -key-threshold=1 -format=json",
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
                f"{VAULT_TLS_COMMAND}vault operator unseal \"$VAULT_UNSEAL_KEY\"",
                container_env={"VAULT_UNSEAL_KEY": unseal_key},
            )
            status = wait_for_vault()

        if root_token:
            vault_command(
                f"{VAULT_TLS_COMMAND}vault secrets enable transit && "
                "vault write -f transit/keys/dmw-user-secrets",
                token=root_token,
            )
            policy = (
                'path "transit/encrypt/dmw-user-secrets" { capabilities = ["update"] }\n'
                'path "transit/decrypt/dmw-user-secrets" { capabilities = ["update"] }\n'
            )
            vault_command(
                f"{VAULT_TLS_COMMAND}vault policy write dmw-user-secrets -",
                token=root_token,
                input_text=policy,
            )
            service_token = vault_command(
                f"{VAULT_TLS_COMMAND}vault token create -policy=dmw-user-secrets "
                "-orphan -format=json",
                token=root_token,
                capture_output=True,
            )
            try:
                token = str(json.loads(service_token.stdout)["auth"]["client_token"])
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                raise RuntimeError("Vault did not return an application token.") from exc
            write_secret(VAULT_TOKEN_PATH, token)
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
    ensure_local_secrets()
    run([*COMPOSE, "up", "-d", "mongo", "vault"])
    ensure_vault_transit()

    build_token = get_github_build_token()
    build_env = os.environ.copy()
    # Compose expects this BuildKit secret to exist. An empty value still lets
    # public dependencies build; private dependencies then report their normal
    # Git authentication error instead of requiring a platform-specific setup.
    build_env["GITHUB_BUILD_TOKEN"] = build_token or ""
    try:
        run([*COMPOSE, "up", "-d", "--build"], env=build_env)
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
