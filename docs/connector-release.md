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
  Job["connector-release job (GitHub Actions, by hand)"] -- "signs with HisQu's updater key" --> Artifact["artifact connector-release-&lt;version&gt;"]
  Artifact -- "operator copies" --> Folder["server: release_folder/&lt;version&gt;/ + current"]
  Folder --> Tray["tray: checks every 4 min, verifies, installs on Install"]
  Folder --> Web["web app: Download button, or the install command"]
  Folder --> Script["/connector/install.sh: Linux and macOS"]
```

## RE-1 · Johannes, once: the updater signing key (O-5)

The key signs every update. The tray accepts only updates signed with it. Whoever holds it can
ship code to every connector, so it belongs to HisQu, not to a person's laptop or the DMW server.
Nobody has made it yet; these steps make it.

1. **Make the key on a trusted PC**, not a shared or fleet machine. In a terminal, from the
   repository:

   ```sh
   cd connector/packaging/tray
   npm ci
   npx tauri signer generate --write-keys dmw-updater.key
   ```

   It asks for a password. Use a long random one from your password manager. It writes
   `dmw-updater.key` (private, encrypted with that password) and `dmw-updater.key.pub`.
2. **Store them in GitHub**, repository `HisQu/datamodel-workflow`, Settings › Environments ›
   New environment `connector-release` (the release job's build uses it):
   - Required reviewers: yourself, so no run reaches the key without your approval.
   - Deployment branches: only `v2` (or the branch releases come from).
   - Environment secret `TAURI_SIGNING_PRIVATE_KEY`: the whole content of `dmw-updater.key`.
   - Environment secret `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`: the password.
   - Variable (not secret) `DMW_UPDATER_PUBLIC_KEY`: the whole content of `dmw-updater.key.pub`.
3. **Keep an offline backup** of `dmw-updater.key` and its password, apart from each other:
   for example the key on an encrypted USB stick in a safe place, and the password in HisQu's
   password manager. Without the key, no update can ever reach installed trays again; every
   PC would need a manual reinstall with a new key.
4. **Delete the key files from the PC** once stored and backed up.

If the key leaks: make a new one, publish one last release signed with the old key that carries
the new public key, then switch the secrets. Trays that miss that release need a reinstall.

## RE-2 · Making a release

1. Set the version in `connector/package.json` (one version names the connector, the tray and
   the release) and commit it through the usual gate.
2. Start **connector-release** by hand (Actions › connector-release › Run workflow, or
   `gh workflow run connector-release.yml --ref <branch>`). Its tray job refuses to run without
   the key. With **tray** off (`-f tray=false`), it builds the Linux and macOS packages and the
   install script only, needs no key, and offers them for download only, as RE-6 does.
3. Download the artifact `connector-release-<version>`. It holds the folder `<version>/` with
   the installers, the update archives, their `.sig` files, the Linux and macOS packages, the
   install script, `latest.json`, `downloads.json` and `SHA256SUMS`.

Later, an hourly candidate check and the fleet canary start this job for new adapter versions
that passed their tests (provider-updates report §3, §5 items 2, 3 and 5). They change when the
job runs, not what it does.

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
  update … and restart**; it installs between turns. Installing by itself when idle is a tray
  setting (`install_when_idle`) that stays off until Johannes approves that policy.
- **Going back:** if a new version's connector keeps failing before it ever ran, the menu
  offers **Go back to version …**, the last version that ran, from the same signed channel.

## RE-5 · Testing the signing without the real key

`just test-tray-update-signing` makes a throwaway key in a temporary folder, signs a stand-in
installer the way the release job does, writes the manifests, and checks the signature as the
tray's updater does: accepted, refused when changed, bound to its version. The folder and key
are deleted on every exit.

## RE-6 · An unsigned release before the key exists

Until RE-1 is done, a PC can build a release without the updater key:
`just connector-release-unsigned` (default folder `.local/dmw/connector-releases`). It runs the
release job's steps for this PC's system and writes `<version>/` with `downloads.json` and
`SHA256SUMS`, and `current`: on Windows the installer (Rust and Node needed); on Linux or macOS
that system's package and the install script (Node and uv needed). Runs on several systems
add to one version folder: copy their files together before the last run, whose manifests
then name them all. Offer it as in RE-3; the web app's Download button and the install command
then serve it.

Such a tray checks no updates, and the folder has no `latest.json`, so no tray is offered one.
Its installer carries no code signature, so Windows warns as in RE-4. When the first signed
release comes, people install it once by hand over the unsigned one; updates work from then on.

## RE-7 · Linux and macOS: one command

Johannes, 29 Oct: "command i would expect to like downloadthe package from somewhere and install
it and do all the stuff for you that it can". On Linux and macOS the Connectors page shows one
line with a copy button, as Tailscale does (F47):

```sh
curl -fsSL https://dmw.example.org/connector/install.sh | sh                     # install, upgrade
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
  5. runs `dmw-connector pair <origin> --if-not-paired --no-run-hint`: the browser opens where
     there is one, otherwise it shows the code to enter on the Connectors page;
  6. runs `dmw-connector agents setup`, the setup's look-up and questions for Claude Code and
     Codex (CN-3, F117), in the terminal;
  7. starts the service and checks that it keeps running.
- **Again,** it upgrades in place: the new version beside the old, `current` switched, the
  pairing kept, the service restarted. **`--uninstall`** stops and removes the service, has the
  connector delete what it keeps (`forget --all`: keys, pairings, API keys, configuration,
  data), and removes the program, the link and the `PATH` line. Revoke the PC in the web app.
- **Without a desktop:** pairing needs a Secret Service on the session bus (GNOME Keyring,
  KWallet, KeePassXC); without one, `pair` stops before it shows a code (Q-48). Without a
  systemd user session, nothing starts at sign-in, and the script says to run `dmw-connector run`.
- **Trust** is the server's HTTPS, as for the installers (CI-9). macOS: `curl` marks no
  download as quarantined, so Gatekeeper is not expected to block the ad-hoc-signed executable
  (unproven until it runs on a Mac).
- **Tested** end to end on Linux by `just test-connector-install-linux <release folder>`:
  install, pairing, the service, an upgrade in a terminal and `--uninstall`, against a
  fictional server built from the checkout, in disposable containers.
- **Not yet:** the tray on Linux and macOS (ADR-0036) and an Intel Mac package.
