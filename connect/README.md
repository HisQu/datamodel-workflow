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
Connect `run` and `status` never start login; explicit `sign-in` delegates only
GTA's fixed native auth plan. Connect reads or copies no authentication files and
accepts no provider credentials from the website. Keep authentication in the dedicated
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
authentication. Connect reads or copies no authentication files; its explicit
`sign-in` action delegates supported native auth commands to GTA. A missing sign-in, unsupported installation or failed probe cannot grant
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

## Native development packages

The maintained [Briefcase console application](https://briefcase.beeware.org/en/stable/how-to/building/cli-apps/)
wraps this same CLI. Windows produces a per-user MSI without a launcher installer;
macOS produces a host-architecture PKG. Build on the target OS with Python 3.12:

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path (Get-Location) '.local/packaging-tools'
uv sync --project connect --frozen --group packaging --no-default-groups --python 3.12
uv run --project connect --no-sync python connect/packaging/build.py
```

Run these commands from the repository root. On macOS set
`UV_PROJECT_ENVIRONMENT="$PWD/.local/packaging-tools"` instead. The build exports
the companion's frozen `uv.lock`, builds its exact runtime wheels, and supplies
only those wheels to Briefcase with dependency resolution disabled. Registry
wheel SHA-256 values must match the existing lock; registry source builds fail
this check rather than silently bypassing it. GTA is built from the exact Git
revision exported by that lock. It runs the
bundled `--help` before packaging; it never pairs, probes providers, installs the
package, or enables startup. Artifacts are in `connect/dist/`; generated build
trees and wheels are ignored. The manual `connect-release` workflow uses the
existing read-only GitHub App dependency authentication and builds on both OSes.

Windows packages are unsigned; macOS development packages use ad-hoc application
signing with installer signing and notarization disabled. These artifacts are
for authorized development testing. `LicenseRef-Unspecified` and the included
development notice grant no redistribution rights. `--release` and the workflow
public-release option stop before dependency authentication or building. Public
distribution remains blocked until the maintainer supplies a license, signing
identities and independently verified Windows signatures/macOS notarization,
and native install/upgrade/uninstall acceptance on supported architectures.
No signed release or macOS execution has been demonstrated locally.

The packaged Windows command is `dmw-connect.exe`; macOS's native executable is
`DMW Connect.app/Contents/MacOS/DMW Connect`. Use the existing `pair`, `configure`,
`run` and `status` commands. Login startup remains an explicit user action.
Windows uninstall invokes only `startup disable` before removal; on macOS run
`startup disable` before removing the package. This removes the DMW registration,
not provider profiles or keyring credentials. Updating uses the OS installer;
there is no custom updater or silent provider installation.

## Explicit local setup actions

Save the website origin and selected provider paths once in non-secret local
configuration. Commands consume this file only when `--config` is supplied;
direct `run`/`status` options remain available. For example, on Windows:

```powershell
$config = Join-Path $env:LOCALAPPDATA 'DMWConnect/config.json'
dmw-connect --server https://your-dmw-site.example --config $config configure --codex-home 'C:/Users/you/AppData/Local/DMWConnect/Codex'
dmw-connect --config $config sign-in openai
dmw-connect --config $config status
dmw-connect --config $config pair --label 'My computer'
dmw-connect --config $config run
```

`sign-in` executes only GTA's verified provider-owned plan in the visible terminal,
with no auth-output capture. Codex uses its selected dedicated profile and forced
ChatGPT sign-in; Claude uses its native subscription-auth command. Gemini returns
manual guidance and the concrete dedicated `state_home` to select as
`GEMINI_CLI_HOME`; Connect does not launch its interactive REPL. A native auth
process exit does not prove sign-in or completion readiness. Run `status` as a
separate read-only recheck afterward. Unknown installations remain blocked or
manual; Connect never installs or updates provider CLIs.

For a packaged application, login startup is explicit and applies at the next
login; it does not launch a second runner immediately:

```powershell
dmw-connect --config $config startup enable
dmw-connect --config $config startup status
dmw-connect startup disable
```

Source-checkout Python executables cannot enable startup. Disable removes only
the installed executable's owned registration without reading configuration or
keyring data. Existing running work, pairing credentials and provider profiles
are preserved. macOS uses the corresponding native executable and per-user
LaunchAgent; native macOS installation/startup acceptance remains pending.

Future signed Windows releases may hand an explicitly selected MSI to Windows
Installer:

```powershell
dmw-connect update --package 'C:/Downloads/DMW-Connect.msi' --sha256 '<release MSI SHA-256>' --version '0.2.0'
```

Development builds have no shipped trusted release policy, so this command stops
before reading the selected asset or invoking native verification/install tools.
A future signed build must include its fixed product identity and trusted
publisher certificate hashes in `dmw_connect/release-policy.json`; user
configuration and the selected artifact cannot supply this trust. The handoff
checks the selected hash, native Authenticode trust, publisher and MSI product
identity/version against the same staged bytes, protected from writing/deletion
through installer exit. Windows Installer owns upgrade/downgrade rules and UI;
there is no download service, self replacement or mutable version store.

Run, sign-in and installer handoff share one local OS lease. Stop the runner
before sign-in or update; active work is never silently interrupted. During a
native handoff, terminal interrupts leave Connect waiting for the native action
to finish or be cancelled in its UI. An installer receipt reports only its exit
code and handoff/restart/cancellation or unknown outcome. It does not prove which
version is now running or that rollback succeeded; follow native restart prompts
and recheck afterward. macOS updates remain manual pending signed/notarized
native acceptance. These tests/builds perform no installation, sign-in or
persistent startup registration on the developer's machine.
