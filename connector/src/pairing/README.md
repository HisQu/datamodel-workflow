# pairing/

The device-authorization flow (RFC 8628) that pairs this PC with a user account.

`pairDevice` pairs, or replaces a pairing. With `keepCurrentPairing` (`pair --if-not-paired`), a
pairing that counts (`identity/`'s `readLocalPairing`) stays as it is: `already_paired`. Anything
else is replaced only while the connector lock for that server is held, so never while the
connector that uses it runs or another pairing is under way; then the answer is `busy`, and the
server is asked for nothing. The new key and record are written only once the server approved
the device; denial, expiry and errors leave the old ones as they were.

The lock is the one the running connector holds (`runtime/processLock.ts`). Pairing is a lower
layer than the runtime (`layers.json`), so `pairDevice` takes it as a port, `takeConnectorLock`,
and the command line passes `ProcessLock.acquire` in.
