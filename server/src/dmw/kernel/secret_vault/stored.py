"""A sealed secret as an app record stores it: base64 of the nonce and the ciphertext.
Only persistence adapters use it; records and services carry `SealedSecret`."""

from __future__ import annotations

import base64

from dmw.kernel.persistence.stored_documents import StoredDocument
from dmw.kernel.secret_vault.vault import SealedSecret


class StoredSealed(StoredDocument):
    kek_id: str
    nonce: str
    ciphertext: str

    @classmethod
    def of(cls, sealed: SealedSecret) -> StoredSealed:
        return cls(
            kek_id=sealed.kek_id,
            nonce=base64.b64encode(sealed.nonce).decode(),
            ciphertext=base64.b64encode(sealed.ciphertext).decode(),
        )

    def sealed(self) -> SealedSecret:
        return SealedSecret(
            kek_id=self.kek_id,
            nonce=base64.b64decode(self.nonce),
            ciphertext=base64.b64decode(self.ciphertext),
        )
