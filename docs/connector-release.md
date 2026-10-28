# Releasing the DMW Connector

How a signed connector release is made and offered (ADR-0036, O-4, O-5;
[plan](plans/connector-installer.md)). One release carries the connector executable with its
exact, tested ACP adapters, the tray and the installer. The programs those adapters were tested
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
  Folder --> Web["web app: Download button"]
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
   `gh workflow run connector-release.yml --ref <branch>`). It refuses to run without the key.
3. Download the artifact `connector-release-<version>`. It holds the folder `<version>/` with
   the installers, the update archives, their `.sig` files, `latest.json`, `downloads.json` and
   `SHA256SUMS`.

Later, an hourly candidate check and the fleet canary start this job for new adapter versions
that passed their tests (provider-updates report §3, §5 items 2, 3 and 5). They change when the
job runs, not what it does.

## RE-3 · Offering it on a DMW server

1. Set `threads.connector_hub.release_folder` to a folder the server can read, such as
   `/srv/dmw/connector-releases`.
2. Copy the release's `<version>/` folder into it. Keep the older version folders: the tray's
   recovery route installs the last version that ran.
3. Write the version into the file `current` in that folder. From then on, trays see it within
   a few minutes, and the Connectors page offers its installer. No restart is needed.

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

Until RE-1 is done, a Windows PC can build a release without the updater key:
`just connector-release-unsigned` (default folder `.local/dmw/connector-releases`). It runs the
release job's Windows steps on this PC (Rust and Node needed) and writes `<version>/` with the
installer, `downloads.json` and `SHA256SUMS`, and `current`. Offer it as in RE-3; the web app's
Download button then serves it.

Such a tray checks no updates, and the folder has no `latest.json`, so no tray is offered one.
Its installer carries no code signature, so Windows warns as in RE-4. When the first signed
release comes, people install it once by hand over the unsigned one; updates work from then on.
