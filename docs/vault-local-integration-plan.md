# Lokaler Vault-Nachweis und Plan für Sitzung 2

## Scope of this session

Dies ist ausschließlich ein lokaler, wegwerfbarer Nachweis. Er ergänzt keinen
Service zum DMW-Backend, verändert keine LLM-/Generierungspfade und führt keine
produktive API-Key-Verwaltung ein. Vault läuft nur im absichtlich unsicheren
Entwicklungsmodus und ist an Loopback gebunden.

Das geprüfte Referenzprojekt verwendet Vault Transit zum Umhüllen eines neuen
DEK, AES-256-GCM zum Verschlüsseln und MongoDB für das Ciphertext-Envelope. Die
Abhängigkeiten sind `pymongo`, `requests` und `cryptography`; es bringt keine
produktive Konfiguration, Authentifizierung, TLS, Vault-Persistenz oder
Zugriffsrichtlinien mit.

## Architecture decision

```text
DMW frontend -- validation request only --> DMW API (existing route)
       |                                      |
       +-- no browser key storage              +-- existing key restoration

Separate local proof (not imported by DMW) --> Vault Transit (dev, loopback)
                                         +--> MongoDB (local, loopback)
```

Die Integrationsgrenze liegt absichtlich außerhalb von
`src/datamodel_workflow/`. `docker-compose.vault-local-proof.yml` startet
eigenständig benannte lokale Testcontainer;
`scripts/vault_local_proof.py` implementiert das beschriebene Envelope-Format.
Damit bleiben die produktive DMW-Compose-Datei, MongoDB-Datenbank und alle
Workflow-Worker unverändert.

The frontend previously stored the submitted key and validation status in
`sessionStorage`. It now discards the key after validation and clears legacy
entries. The backend validation route still places the submitted key in the
process environment only for the duration of the provider check, then restores
the previous value; this existing temporary behavior is covered by its tests.

## Local commands

Requirements: Docker Desktop and the Python 3.12 DMW environment. The existing
`python-jose[cryptography]`, `pymongo`, and `requests` dependencies cover the
local proof; no production dependency was added.

```powershell
Copy-Item .env.vault-local-proof.example .env.vault-local-proof
docker compose --env-file .env.vault-local-proof -f docker-compose.vault-local-proof.yml up -d
.\.venv\Scripts\python.exe scripts\vault_local_proof.py --env-file .env.vault-local-proof
.\.venv\Scripts\python.exe scripts\vault_local_proof.py --env-file .env.vault-local-proof --exercise-encryption
```

The first command only checks availability of Vault and MongoDB. The second
enables Transit and creates the local key if needed, uses the hard-coded
fictitious value `dmw-fictitious-key-not-a-real-secret`, verifies that MongoDB
has no plaintext, decrypts it in memory, and deletes the proof record in a
`finally` block. It refuses the exercise unless `DMW_VAULT_PROOF_LOCAL_ONLY=true`
and both URLs resolve to loopback.

To remove the isolated services and their test volume:

```powershell
docker compose --env-file .env.vault-local-proof -f docker-compose.vault-local-proof.yml down -v
```

## Test result for this session

Executed successfully on 2026-10-19 with Docker Desktop: service reachability
passed, and the encryption exercise stored no plaintext, decrypted the
fictitious value in memory, and removed its record. Python compilation passed;
the existing API-key validation test module passed (3 tests). The React
production build was started twice but did not complete within the tool's
30-second execution window, so it is not recorded as a passing build. A direct
`tsc --noEmit` check also cannot parse the installed `react-i18next` typings
with this repository's TypeScript 4.9.5; that dependency/version mismatch is
pre-existing and outside this local proof. No real credentials are used by the
sample config or proof script.

## Session 2: explicitly open work

1. Decide whether users need persisted BYOK at all; if yes, define threat model,
   authentication/authorization, tenant ownership, deletion/rotation, audit,
   retention, and incident handling before wiring a secrets service into DMW.
2. Replace Vault dev mode with managed/persisted Vault, TLS, non-root token,
   narrowly scoped Transit policy, AppRole/Kubernetes authentication, and key
   rotation/versioning.
3. Design a DMW server-side secret service behind an interface; never expose
   decryption to a client and never pass keys through logs, caches, task
   payloads, or process-global environment variables.
4. Add authenticated API endpoints and migration only after a security review;
   integrate with provider calls through short-lived in-memory use rather than
   altering existing LLM workflows opportunistically.
5. Pin/review the selected reference implementation or package it internally, add tests
   for encryption envelopes, authorization, cleanup, rotation, and error paths,
   and update operational runbooks.
