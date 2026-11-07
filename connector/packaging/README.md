# Connector packaging (ADR-0036, accepted 27 Oct 2026)

The plan is [docs/plans/connector-installer.md](../../docs/plans/connector-installer.md); releasing
is [docs/connector-release.md](../../docs/connector-release.md). Nothing here holds connector
behaviour: the connector (`src/`) stays its one owner, and the tray only shows and forwards.

- The connector as one executable: `npm run package` in `connector/` (`scripts/package-sea.mjs`)
  writes `dist-sea/dmw-connector[.exe]`, a Node 24 single executable application with the
  keyring add-on, the tool SDKs and the ACP adapters inside (`src/packaged/`).
- `unix/`: the Linux and macOS package and its install script (docs/connector-release.md RE-7).
  `pack-unix-package.mjs` packs the executable built on this system as
  `dmw-connector-<version>-<os>-<arch>.tar.gz` and copies `install.sh` beside it, which the
  server serves at `/connector/install.sh` with its own address written in. The script only
  installs files and the service; pairing, the agent setup and the erase (`forget
  --installation`) are the connector's.
  `just test-connector-install-linux <release folder>` runs it end to end in disposable
  containers: install, upgrade and removal against a fictional server.
- `tray/`: the Tauri 2 tray and its per-user installer.
  - `just check-tray`: its tests and lints, and the release signatures' checks.
    `just test-tray-update-signing`: the release signing, checked by the updater's own code.
  - Releases (docs/connector-release.md): `just connector-release` builds one with no secret,
    `just connector-release-sign` signs it beside the key, `just connector-updater-key` keeps
    that key.
  - Icons: `uv run --no-project connector/packaging/tray/icons/generate_tray_icons.py --preview <png>`
    redraws the four state icons from DMW's logo.
  - Build: put the connector executable at `tray/src-tauri/binaries/dmw-connector-<target triple>[.exe]`,
    then `npx tauri build` in `tray/` (CLI pinned in `tray/package.json`). The release job does
    this per system and signs the updates.
  - Test builds take their own identity: `npx tauri build --config <json>` with another
    `productName`, `identifier` and link scheme (`dmw-connector-<something>`). Such a build runs
    the connector only with `DMW_TRAY_CONNECTOR_CONFIG` and `DMW_CONNECTOR_DATA_DIRECTORY` set,
    never with the person's own configuration. Install it only into a scratch folder
    (`setup.exe /S /D=<folder>`), never on someone's desktop.
  - Uninstalling with the data (C1-P6): `windows/hooks.nsh` stops the tray, waits for its
    connector and runs the tray's erase mode (`src-tauri/src/uninstall.rs`, `--erase-installation`),
    which has the connector erase this installation and reads its outcome; the program goes only
    once that finished (docs/connector-release.md RE-4).
    `connector/packaging/tray/scripts/test-installer-windows.ps1` checks the real installer, only on
    a disposable GitHub-hosted runner (workflow `connector-installer`, label `ci-installer`).
  - Settings of the tray: `tray-settings.json` in its configuration folder
    (`update_check_interval_seconds`, default 240; `install_when_idle`, off until Johannes
    approves it).
