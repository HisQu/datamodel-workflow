# Releasing the DMW Connector

How a signed connector release is made and offered (ADR-0036, O-4, O-5;
[plan](plans/connector-installer.md)). One release carries the connector executable with its
exact, tested ACP adapters, the tray and the installer for Windows and macOS, and for Linux and
macOS the executable as a package that one command installs (RE-7). The programs those adapters were tested
with are not in it: for Claude Code and Codex the PC owner chooses the bundled one, which the
setup offers to download with the connector (ticked unless their own install is found) and the
connector then downloads from the registry, hash-checked against the release's lockfile, or
their own install, which updates itself (Johannes, 27 Oct). OpenCode is always the person's
own (O-3).

```mermaid
flowchart LR
  Build["build: fleet jobs (or the connector-release workflow), no secret"] -- "tray trusts the public key in tauri.conf.json" --> Built["&lt;version&gt;/: installers, packages, download manifests"]
  Built -- "just connector-release-sign, on the PC with the key" --> Signed["+ .sig files and latest.json, each signature checked"]
  Signed -- "operator copies" --> Folder["server: release_folder/&lt;version&gt;/ + current"]
  Folder --> Tray["tray: checks every 4 min, verifies, installs on Install or the page's Update"]
  Folder --> Web["web app: Download button, Update per PC, or the install command"]
  Folder --> Script["/connector/install.sh: Linux and macOS"]
```

## RE-1 · The updater key (O-5, F159)

The key signs every update. The tray accepts only updates signed with it: its public key is built
in from `connector/packaging/tray/src-tauri/tauri.conf.json` (`plugins.updater.pubkey`). Whoever
holds the private key can ship code to every connector. It is DMW's own key pair; no outside
authority is involved. Johannes, 3 Nov: "if a signing process is necessary make one up ourselves
we certainly can do that for the proper way" (F159).

- **Where it lives:** on the PC that signs releases, in a folder only its user can read
  (`~/.dmw-secrets/dmw-connector-updater/`, or `DMW_UPDATER_KEY_FOLDER`): the private key,
  encrypted for that Windows user (DPAPI), and its public key. The key has no password of its
  own, so none can leak: Tauri's signer prints the new key to `generate`'s output pipe, which
  stores it encrypted, and signing hands it to the signer in its environment only, never as an
  argument. `just connector-updater-key generate` made it on 3 Nov (key `E8623134C00BDFCE`),
  signed a probe and checked it.
- **Never on the fleet or on GitHub.** Fleet jobs would carry it into other hosts' inputs and
  logs. A GitHub environment of this private repository can't require a reviewer (that needs
  Enterprise), so anyone who can push could read its secrets with a workflow change.
- **One backup** on another PC of Johannes's, in a user-only folder:
  `just connector-updater-key backup --to <ssh host>` copies the key and its public key there
  and checks both copies byte for byte. Without the key, no update can reach installed trays
  again; every PC would need a manual reinstall of a release with a new key.
- **If it leaks:** make a new one, publish one last release signed with the old key whose tray
  carries the new public key, then sign with the new one. Trays that miss that release need a
  reinstall.

## RE-2 · Making a release

1. Set the version in `connector/package.json` (one version names the connector, the tray and
   the release) and commit it through the usual gate.
2. **Build** each system's part with `just connector-release` (build-release.mjs), usually as a
   fleet job on a Windows host with Rust and a native Linux host, and copy their files into one
   `<version>/` folder (RE-6 says how runs combine). No secret is needed or given. The
   `connector-release` workflow builds the same, macOS included, when GitHub Actions can run.
   **The wheels from other repositories.** A release carries `embedding`, from HisQu/Embedding,
   which a build job can't reach. Its reviewed wheel is built once on a PC with access (`just
   tool-wheels`) and its sha256 pinned in `scripts/tool_wheels.toml`; each build job gets that
   file as an input and passes its folder with `--carry-wheels <folder>`. The build stops
   unless the folder holds exactly one wheel of the pinned version with the pinned digest. Its
   builds aren't reproducible, so rebuilding gives other bytes: carry the reviewed file, not a
   new build. A build without `--carry-wheels` carries only this repository's packages; a
   release job checks that the connector it built names `tool-wheels/embedding-<version>-…`.
   **macOS Apple Silicon** comes from the `connector-release` workflow, started by hand once
   for the pushed release commit with only macOS: `gh workflow run connector-release.yml --ref
   <branch> -f tray=true -f macos_only=true`. Take its `connector-darwin-aarch64` and
   `connector-package-darwin-aarch64` artifacts' files into the version folder. Its runner
   can't reach HisQu/Embedding either and gets no wheel input, so the macOS connector doesn't
   carry `embedding` yet; a tool that pins it needs a `find_links` folder there.
3. **Sign** on the PC that holds the key: `just connector-release-sign <folder>/<version>`. It
   signs each update file (`*-setup.exe`, `*.app.tar.gz`) for that version and writes
   `latest.json`, `downloads.json` and `SHA256SUMS`. Before `latest.json` names a signature, it
   checks it as the tray will: the trusted key, the exact file, the version. A release signed
   with any other key, or for another version, writes no `latest.json`.

Later, an hourly candidate check and the fleet canary start the build for new adapter versions
that passed their tests (provider-updates report §3, §5 items 2, 3 and 5). They change when it
runs, not what it does.

## RE-3 · Offering it on a DMW server

1. Set `threads.connector_hub.release_folder` to a folder the server can read, such as
   `/srv/dmw/connector-releases`.
2. Copy the release's `<version>/` folder into it. Keep the older version folders: the tray's
   recovery route installs the last version that ran.
3. Write the version into the file `current` in that folder. From then on, trays see it within
   a few minutes, the Connectors page offers its installer or its install command, and
   `/connector/install.sh` installs it. No restart is needed.

To withdraw a release, write the previous version into `current`. The release channel
(`/api/connectors/releases/…`) is public: trays ask before anyone signs in.

## RE-4 · What testers and users see

- **Windows:** the installer is not code-signed yet, so SmartScreen says "Windows protected your
  PC". Choose **More info**, then **Run anyway**. It installs for the person alone, without
  administrator rights. Signing comes with the university's DFN/GÉANT code-signing certificate
  (kept on record, F47).
- **macOS:** builds stay unsigned by Apple (Johannes, O-4, 27 Oct: "we just keep unsigned … i
  can go there when it becomes necessary"). They are ad-hoc signed, so Apple Silicon runs them,
  but Gatekeeper blocks the first start. Open **System Settings › Privacy & Security** and
  choose **Open Anyway** (macOS asks for an administrator's password). Apple's Developer ID
  (99 USD a year) and notarisation would remove that step, if it becomes necessary.
- **Updates:** the tray checks 15 seconds after it starts, then every 4 minutes while
  connected, and downloads a new release in the background. The menu then shows **Install
  update … and restart**; it installs between turns. On the Connectors page the PC's line shows
  **Update to …** as soon as the server offers a newer release: one click there checks,
  downloads, verifies and installs it through that PC's tray (feature `updates/1`, F159).
  Installing by itself when idle is a tray setting (`install_when_idle`) that stays off until
  Johannes approves that policy.
- **The first keyed release:** a tray trusts only the key it was built with. Releases up to
  0.1.6 were built without one, so 0.1.7, the first that carries it, is installed by hand once;
  every release after that comes from within the app.
- **Going back:** if a new version's connector keeps failing before it ever ran, the menu
  offers **Go back to version …**, the last version that ran, from the same signed channel. The
  tray installs that version only, never another one the server offers in its place.
- **Removing it on Windows** (C1-I2, built provisionally): Settings › Apps › DMW Connector ›
  Uninstall. Without **Delete the application data**, only the program goes; pairing, settings
  and data stay for a reinstall. With it:
  1. the tray stops, its connector is waited for, and the start at sign-in goes;
  2. the connector erases what this installation keeps (`forget --installation`;
     docs/components/connector.md, "As built: one Windows root and one eraser");
  3. the program goes only once that has finished. Otherwise a message names what stays and how
     to finish, and the program stays so that uninstalling again can.

  The API keys every DMW Connector of the Windows user shares stay in Windows Credential Manager,
  and the message says how to delete them there.

  Unattended: `uninstall.exe /S /DELETEAPPDATA _?=<installation folder>` does the same and waits.
  `_?=` must come last and unquoted, so that the uninstaller runs in place rather than as a copy
  in the temporary folder that returns at once. Its exit code is then 0 only once the erase
  finished. Running in place, it can't delete itself: `uninstall.exe` and its folder stay, to be
  deleted after it. An update never removes data.
  Revoke the PC on the Connectors page as well. The release's real installer is checked on a
  disposable GitHub-hosted runner by `connector/packaging/tray/scripts/test-installer-windows.ps1`
  (workflow `connector-installer`, pull request label `ci-installer`).

## RE-5 · Testing the signing without the real key

`just check-tray` runs `release-signatures.test.mjs`: Tauri's own signer, with throwaway keys
in a temporary folder deleted on every exit, signs a stand-in installer; the check the release
tools make accepts it, and refuses it signed with another key, changed, signed for another
version or with its version edited; the manifest writer then writes `latest.json` only for the
trusted key. `just test-tray-update-signing` checks such a signature with the updater's own
library (`minisign-verify`).

## RE-6 · A release not signed yet

`just connector-release` (default folder `.local/dmw/connector-releases`) runs the release's
build steps for this PC's system and writes `<version>/` with `downloads.json` and
`SHA256SUMS`, and `current`: on Windows the installer (Rust and Node needed); on Linux or macOS
that system's package and the install script (Node and uv needed). Runs on several systems
add to one version folder: copy their files together before the last run, whose manifests
then name them all. Offered as in RE-3, the web app's Download button and the install command
serve it at once; trays are offered it only once `just connector-release-sign` has written
its `latest.json`.

Its installer carries no code signature, so Windows warns as in RE-4. Releases up to 0.1.6 were
built before the tray carried the updater key; their trays check no updates, so each PC installs
the first keyed release (0.1.7) by hand once.

## RE-7 · Linux and macOS: one command

Johannes, 29 Oct: "command i would expect to like downloadthe package from somewhere and install
it and do all the stuff for you that it can". On Linux and macOS the Connectors page shows one
line with a copy button, as Tailscale does (F47):

```sh
curl -fsSL https://dmw.example.org/connector/install.sh | sh                     # install, upgrade
curl -fsSL https://dmw.example.org/connector/install.sh | sh -s -- --re-pair     # pair this PC anew
curl -fsSL https://dmw.example.org/connector/install.sh | sh -s -- --uninstall   # remove it all
```

- **The package** is the release's connector executable for that system, the one the tray
  carries elsewhere, packed alone as `dmw-connector-<version>-<os>-<arch>.tar.gz`: Linux
  x86_64 and arm64 (glibc 2.28 or newer), macOS Apple Silicon. It carries its pinned Node
  runtime and its native add-ons, so nothing else is installed. The release job builds each on
  its own runner (`executable`); `connector/packaging/unix/pack-unix-package.mjs` packs it and
  puts the install script beside it.
- **The script** (`connector/packaging/unix/install.sh`, released as
  `dmw-connector-<version>-install.sh`) is served by the server at `/connector/install.sh`
  from the offered release, with the server's `public_origin` and the release's version
  written into its two blank lines; nothing else of a release file changes. The web container
  forwards all of `/connector/` to the server, which answers 404 for anything else there, so
  `curl -f` stops and a shell is never fed the web app's page. The server serves only a file
  that starts with the script's own two head lines, and nothing without a `public_origin`.
- **What it does,** as the person who runs it, never as root and without sudo:
  1. finds the system and the CPU (`uname`; Rosetta counts as Apple Silicon);
  2. downloads the package and the release's `SHA256SUMS` from the same server and stops
     unless they match;
  3. installs into `~/.local/share/dmw-connector/<version>/`, points `current` at it and links
     `~/.local/bin/dmw-connector`, adding `~/.local/bin` to `PATH` in the shell's startup files
     where it is missing;
  4. writes the service that starts the connector at sign-in: a systemd user unit
     (`dmw-connector.service`; not restarted after exit 1 or 2, revoked or not paired) or a
     launchd LaunchAgent (`de.hisqu.dmw.connector.agent`, log in `~/Library/Logs/DMW/`);
  5. runs `dmw-connector pair <origin> --if-not-paired --no-run-hint`: a pairing that counts
     stays (CN-2); otherwise the browser opens where there is one, or it shows the code to enter
     on the Connectors page. If `pair` answers busy (75) while the script's own service runs,
     that service stops and `pair` is asked once more;
  6. runs `dmw-connector agents setup`, the setup's look-up and questions for Claude Code and
     Codex (CN-3, F117), in the terminal;
  7. starts the service and waits up to 90 s for `dmw-connector status --wait-connected`, which
     answers from the running connector's own record of its hub (C1-F4). Installed, paired,
     started and connected are four lines; "Done." follows only a confirmed connection. A
     refusal names the way back (run the same command again) and, under launchd, unloads the
     agent until then; no connection in time names the log. Neither claims the PC is online.
- **Again,** it upgrades in place: the new version beside the old, `current` switched, a
  pairing that counts kept, the service restarted. One the server revoked or refused pairs anew.
- **`--re-pair`** pairs the PC anew without an uninstall, for a revocation it hasn't seen yet,
  another DMW account, or a replacement (Johannes, 5 Nov: "this really needs to be doable
  without console"; the console is the backup): it stops only its own service, runs `pair`
  without `--if-not-paired`, and starts the service with the new pairing once approved. Denied,
  expired, unreachable, busy or interrupted, the pairing, the device key and `connector.toml`
  stay as they were, and the service runs again with them. **`--uninstall`** stops and removes the service, has the
  connector delete what this installation keeps (`forget --installation`: its keys, pairings,
  agents' sign-ins for DMW, configuration and data), and removes the program, the link and the
  `PATH` line. The API keys every connector of the user shares stay in the keychain; the script's
  last words say how to delete them there. If the connector deleted only part (exit 3, such as a
  keychain it can't reach), its lines name what stays, and the program stays for the next
  `--uninstall`. Revoke the PC in the web app.
- **Without a desktop:** pairing needs a Secret Service on the session bus (GNOME Keyring,
  KWallet, KeePassXC); without one, `pair` stops before it shows a code (Q-48). Without a
  systemd user session, nothing starts at sign-in, and the script says to run `dmw-connector run`.
- **Trust** is the server's HTTPS, as for the installers (CI-9). macOS: `curl` marks no
  download as quarantined, so Gatekeeper is not expected to block the ad-hoc-signed executable
  (unproven until it runs on a Mac).
- **Tested** end to end on Linux by `just test-connector-install-linux <release folder>`:
  install, pairing, the service, an upgrade in a terminal, a denied `--re-pair` (pairing and
  configuration byte for byte, the same connector connected again), a revocation the stopped
  connector hadn't seen (reported, nothing claimed online), the run that then pairs anew, an
  approved `--re-pair`, and `--uninstall`, each confirmed as the connector says, against a
  fictional server built from the checkout, in disposable containers. First,
  `connector/packaging/unix/test-install-script.sh` checks the script's own decisions against
  stand-ins in seconds, systemd and launchd alike; it is launchd's only check until a Mac runs one.
- **Not yet:** the tray on Linux and macOS (ADR-0036) and an Intel Mac package.
