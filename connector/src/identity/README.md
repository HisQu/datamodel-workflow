# identity/

This PC's device key pair in the OS keychain, and the local pairing record.

Whether a pairing counts is answered in one place, `readLocalPairing` in `pairingRecord.ts`,
for `pair --if-not-paired`, `run` and `status`. A pairing with a server counts (`paired`) when its
`pairing.json` names that server, no ending is recorded for its connector ID, and the device key
held for the server has the record's public key. Otherwise the answer is `not_paired`,
`ended` (revoked, or refused by the server), `no_device_key` or `device_key_mismatch`. Each of
these means: pair again.
