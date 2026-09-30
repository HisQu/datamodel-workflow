# DMW Connect (source build)

This package keeps a personal machine connected to the DMW website through an
outbound WebSocket. It supports pairing, heartbeat, revocation and one bounded
local completion through GTA. The optional `local` extra installs GTA's restricted
Claude Code SDK adapter. Without it, pairing and presence work but no provider
can execute. Signed installers and guided login are WP19 work.

For a source checkout, install this small package into its own environment:

```powershell
py -3.12 -m venv connect/.venv
connect/.venv/Scripts/python.exe -m pip install './connect[local]'
connect/.venv/Scripts/dmw-connect.exe --server https://your-dmw-site.example pair --label "My laptop"
connect/.venv/Scripts/dmw-connect.exe --server https://your-dmw-site.example run
```

For a reproducible source environment, run
`uv sync --project connect --frozen --extra local` and then
`uv run --directory connect --no-sync dmw-connect ...`.
The `local` extra pins GTA to a reviewed commit; it does not install or sign in
to a provider CLI. A plain `pip install ./connect` installs presence transport
only.

The `pair` command prompts for the short-lived code shown on the website; do not
put the code on the command line. The device credential is stored in the operating
system's credential manager through `keyring`. If that manager is unavailable,
pairing fails closed. The website can revoke a paired device. The local `forget`
command removes its stored credential but does not revoke it on the website.

Only HTTPS website origins are accepted. HTTP is allowed solely for local loopback
development. Pairing and socket authentication do not follow redirects.

The website must enable a technically verified provider/model before dispatch.
DMW Connect sends only observed CLI status and exact SDK-advertised model IDs.
It never accepts a command to run a shell, read a local file, install a CLI or
perform provider login. A cancelled or disconnected call may still have reached
the provider; it is never automatically replayed.

`dmw-connect status` rechecks provider observations locally without a server,
pairing, or keyring access. It prints the same non-secret facts used by the runner,
including unverified discovery states; it does not sign in, install, update, or
submit a model request. During an active connection, cached observations expire
after the refresh interval so a stalled recheck cannot keep advertising readiness.

A recheck has an orchestration deadline (90 seconds by default); `status
--probe-timeout-seconds <seconds>` selects a shorter local deadline. Cancellation
waits for GTA-owned bounded SDK cleanup, so that cleanup may follow the deadline.
Failed or
timed-out rechecks report no readiness and can recover on the next refresh. GTA
owns the SDK connection, model-info and shutdown deadlines. Diagnostic failures
from `status` use a fixed message rather than printing provider exception details.
