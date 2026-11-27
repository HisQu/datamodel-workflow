"""Create ignored local Docker secrets for Vault and a local Vault TLS CA."""

from __future__ import annotations

import ipaddress
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from byok_security import protect_local_secret, protect_secret_directory

ROOT = Path(__file__).resolve().parents[1]
SECRETS = ROOT / ".secrets"
VAULT_SECRETS = SECRETS / "vault"
TLS_SECRET_PATHS = (
    VAULT_SECRETS / "ca.key",
    VAULT_SECRETS / "ca.crt",
    VAULT_SECRETS / "server.key",
    VAULT_SECRETS / "server.crt",
)
# Mounted into the Vault container; ca.key is only needed on the host.
CONTAINER_TLS_PATHS = frozenset(TLS_SECRET_PATHS[1:])


def protect_tls_material() -> None:
    for path in TLS_SECRET_PATHS:
        protect_local_secret(path, container_readable=path in CONTAINER_TLS_PATHS)


def write_secret(path: Path, value: str, *, container_readable: bool = False) -> None:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
    protect_local_secret(path, container_readable=container_readable)


def write_tls_material() -> None:
    ca_key_path = VAULT_SECRETS / "ca.key"
    if all(path.is_file() for path in TLS_SECRET_PATHS):
        protect_tls_material()
        return
    if any(path.exists() for path in TLS_SECRET_PATHS):
        raise RuntimeError(
            "Vault TLS material is incomplete. Restore or remove the complete "
            ".secrets/vault directory before retrying setup."
        )
    now = datetime.now(UTC)
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "DMW Vault Local CA")])
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(ca_name)
        .issuer_name(ca_name)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(ca_key, hashes.SHA256())
    )
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    server_cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "vault")]))
        .issuer_name(ca_cert.subject)
        .public_key(server_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=825))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("vault"),
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )
    protect_secret_directory(SECRETS)
    protect_secret_directory(VAULT_SECRETS)
    ca_key_path.write_bytes(
        ca_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    (VAULT_SECRETS / "ca.crt").write_bytes(
        ca_cert.public_bytes(serialization.Encoding.PEM)
    )
    (VAULT_SECRETS / "server.key").write_bytes(
        server_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    (VAULT_SECRETS / "server.crt").write_bytes(
        server_cert.public_bytes(serialization.Encoding.PEM)
    )
    protect_tls_material()


def main() -> None:
    protect_secret_directory(SECRETS)
    write_secret(
        SECRETS / "dmw_vault_token",
        "replace-after-vault-initialization",
        container_readable=True,
    )
    write_tls_material()
    print("Created local Docker secrets in .secrets/.")


if __name__ == "__main__":
    main()
