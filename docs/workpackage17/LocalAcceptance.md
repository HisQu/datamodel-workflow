# Personal API connection checks

Use the existing local application at `http://127.0.0.1:3012`. Personal keys belong
to the signed-in user and are selected explicitly in thread generation. The older
standalone generation dialogs still use the installation keys.

## Setup

The existing local launcher supplies the same encryption keyring to the backend
and worker, never the frontend. It uses `DMW_CONNECTION_KEYRING` from the already
configured provider credential file when present; otherwise it creates
`.local/wp2/connection-keyring.json` once. Restarting preserves it. Do not delete
that file while keeping the corresponding Mongo data: existing personal keys
would become unreadable. Installation API keys are not copied into personal
connections automatically.

For a deployment, inject `DMW_CONNECTION_KEYRING` as a runtime secret containing
JSON with `active` and `keys`: `active` names the current key ID, and `keys` maps
key IDs to base64-encoded random 32-byte AES keys. It is excluded from public
application settings and their identity. Keep the keyring in the deployment's
secret manager and back it up separately from the database. Local files inherit
the user's filesystem protection; the local launcher is not a production vault.

To rotate, add a new random key under a new ID and make it active while retaining
old IDs needed to decrypt existing records. New connections use the active key;
existing records retain their encryption-key ID. Removing an old key requires
revoking/recreating or explicitly migrating all records that use it first. Restore
both the database and its matching keyring. A missing key produces an operator
failure rather than falling back to an installation credential.

## Manual checks

1. Open Profile, add a labelled connection for one supported provider, and select
   **Test connection**. This performs model discovery, not a completion. The API
   key field clears after submission and never displays the saved key again.
2. Open a research thread, choose the connection, then choose a model. Only that
   personal connection is queried for models. The connection list offers another
   page when needed; two keys for the same provider remain separate choices. Only an
   explicit generation action calls the selected model and may incur API charges.
3. Revoke an unused test connection. It disappears from usable model choices.
   Work queued with that connection asks for a new selection rather than spending
   on another key. A call already dispatched may finish.
4. Sign out and use a different account. The first user's connections and pending
   selections must not appear. Return to the original account to see its metadata.

The backend tests use dummy keys and mock provider discovery; storage behavior
runs against the same disposable local Mongo fixture as other integration tests.
No usage balance, subscription login or monetary spending guarantee is provided
by this slice. Those remaining contracts are tracked in [WP17](../Workpackage17.md)
and [WP18](../Workpackage18.md).
