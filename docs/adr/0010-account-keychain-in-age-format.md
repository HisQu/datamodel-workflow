# ADR-0010: The optional account keychain is end-to-end encrypted in the age format and opened only in the connector

- Status: proposed
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-CONN-4, NFR-6. Source:
  [Q-17](../open-questions.md#q-17--safe-storage-of-per-user-api-keys) ("it should be state
  of the art"). Detail:
  [connector.md CN-10](../components/connector.md#cn-10--the-optional-account-keychain-end-to-end-encrypted).

## Context

Users may keep their API keys in a keychain on their account, stored on the server, so
every PC they pair has them (Q-17). The server never calls a provider, so it never needs to
read a key. Stored ciphertexts outlive the code that wrote them, so the format is hard to
change.

## Options

1. **Server-side encryption with a master key.** The server could read every key; ruled out
   by FR-CONN-4 ("the server holds no readable key").
2. **DMW's own construction** (Argon2id key derivation, XChaCha20-Poly1305 per entry).
   State-of-the-art primitives, but a format only DMW has reviewed.
3. **The age v1 format:** an X25519 identity per keychain, wrapped by an scrypt passphrase
   recipient; one age file per entry, encrypted to the identity's public recipient. A
   published, widely reviewed format with a maintained TypeScript implementation (typage).

## Decision

Option 3. The keychain secret is a generated recovery phrase by default, or a passphrase
that passes a strength check. It is typed only into the connector, never into the browser.

## Consequences

- The server stores the recipient, the wrapped identities and the entries, and learns only
  how many entries exist, their sizes and their times.
- A connector can add a key with the public recipient alone; reading needs the secret once
  per PC.
- A forgotten secret without a recovery copy means entering the keys again. A server
  breach allows offline guessing against scrypt, which a generated secret makes
  impractical.
- age has no associated data, so a rollback to an older keychain is detected by the
  connector remembering the last revision it saw, not by the format.
