"""The one secret vault of the server: secrets DMW must open again, sealed with AES-256-GCM
under a key-encryption key kept outside MongoDB (ADR-0023 PR-2; ADR-0035 for external
connections). Every module that stores such a secret seals it here; none keeps a copy of
the construction."""

from dmw.kernel.secret_vault.stored import StoredSealed
from dmw.kernel.secret_vault.vault import (
    KeyVault,
    SealedSecret,
    VaultOpening,
    generate_key_encryption_key,
    open_vault,
)

__all__ = [
    "KeyVault",
    "SealedSecret",
    "StoredSealed",
    "VaultOpening",
    "generate_key_encryption_key",
    "open_vault",
]
