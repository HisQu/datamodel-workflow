# DMW Connect (source build)

This package keeps a personal machine connected to the DMW website through an
outbound WebSocket. It supports pairing, heartbeat, revocation and one bounded
local completion through GTA. The optional `local` extra installs GTA's restricted
Claude Code SDK adapter and its verified local Codex and Gemini adapters. Without
it, pairing and presence work but no provider can execute. Signed installers and
guided login are WP19 work.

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

Codex uses an explicitly selected dedicated profile, separate from your normal
Codex home. GTA requires the reviewed native Codex CLI version **0.159.2** and
verifies its restricted, tool-free execution boundary. A discovered installation
without that profile remains unverified. Unsupported versions, an unsafe profile,
missing subscription authentication, or an unsuccessful probe cannot grant
readiness. GTA declares which request settings the connection can enforce;
the provider retains its account and native execution limits. Codex supports
provider-managed output, selected explicitly as `max_output_tokens: null` in
DMW, with a positive frozen estimate for DMW's usage guard. It cannot satisfy a
numeric output-cap policy. This path is currently verified on Windows x64 only.

Choose a dedicated directory and sign in using the official provider CLI in that
profile. For example, in a separate PowerShell terminal:

```powershell
$env:CODEX_HOME = Join-Path $env:LOCALAPPDATA 'DMWConnect/Codex'
codex login
codex login status
```

Complete the provider's ChatGPT browser sign-in. This follows the official
[Codex authentication instructions](https://learn.chatgpt.com/docs/auth);
[CODEX_HOME selects Codex's state directory](https://learn.chatgpt.com/docs/config-file/config-advanced).
Connect does not start login, read or copy authentication files, or accept provider
credentials from the website. Keep provider authentication in the dedicated
profile; do not copy credentials from your default home.

Use that same directory for both commands:

```powershell
dmw-connect status --codex-home 'C:/Users/you/AppData/Local/DMWConnect/Codex'
dmw-connect --server https://your-dmw-site.example run --codex-home 'C:/Users/you/AppData/Local/DMWConnect/Codex'
```

If GTA cannot resolve the native executable from the official installation, add
`--codex-executable <absolute-path-to-native-codex.exe>` to both commands. GTA
verifies this executable and version; this option is not a shell command. Status
reports GTA's non-secret blocked, signed-out, or unverified reason without
exposing profile paths. No profile is inferred from the server or copied into a
Connect settings store.

Gemini also uses an explicitly selected dedicated profile. GTA verifies the
official `@google/gemini-cli` **0.62.0** package's `bundle/gemini.js`, its bundle
contents and the selected Node executable before allowing its restricted local
adapter. This path is currently verified on Windows x64 only. Provide all three
absolute paths together: `--gemini-home`, `--gemini-bundle` and `--gemini-node`.
An incomplete configuration is rejected locally; omitting all three leaves
Gemini unverified. GTA owns provider authentication, model discovery, request
controls and the tool-free execution boundary.

The Gemini home is the parent of the provider's `.gemini` directory, separate
from your normal home. In a separate PowerShell terminal, select that directory
and start the official CLI without a model prompt:

```powershell
$env:GEMINI_CLI_HOME = Join-Path $env:LOCALAPPDATA 'DMWConnect/Gemini'
New-Item -ItemType Directory -Force -Path $env:GEMINI_CLI_HOME | Out-Null
& 'C:/Program Files/nodejs/node.exe' 'C:/path/to/@google/gemini-cli/bundle/gemini.js'
```

Select **Sign in with Google**, complete the provider's browser sign-in and exit
the CLI. The official [Gemini authentication guide](https://geminicli.com/docs/get-started/authentication/)
describes this flow; [GEMINI_CLI_HOME selects the parent of `.gemini`](https://geminicli.com/docs/reference/configuration/#environment-variables-and-env-files).
Keep this dedicated profile for GTA's managed settings and provider-owned
authentication. Connect does not initiate login or read or copy authentication
files. A missing sign-in, unsupported installation or failed probe cannot grant
readiness.

Use the same three paths for the local recheck and outbound connection:

```powershell
dmw-connect status --gemini-home 'C:/Users/you/AppData/Local/DMWConnect/Gemini' --gemini-bundle 'C:/path/to/@google/gemini-cli/bundle/gemini.js' --gemini-node 'C:/Program Files/nodejs/node.exe'
dmw-connect --server https://your-dmw-site.example run --gemini-home 'C:/Users/you/AppData/Local/DMWConnect/Gemini' --gemini-bundle 'C:/path/to/@google/gemini-cli/bundle/gemini.js' --gemini-node 'C:/Program Files/nodejs/node.exe'
```

These are local configuration paths, not shell commands or website-controlled
parameters. Codex and Gemini options can be supplied together; each retains its
own profile. Status reports only GTA's non-secret observations, without profile
paths. No provider installation, login or model request is performed by the
offline Connect tests.
