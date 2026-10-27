# Connector packaging (built provisionally, awaiting acceptance)

The plan and the measurements are in
[docs/plans/connector-installer.md](../../docs/plans/connector-installer.md). Nothing here holds
connector behaviour; the connector (`src/`) stays its one owner.

- `spike/`: the single-executable spike (CI-2).
  - `entry.mjs` dispatches the internal subcommands the connector itself should own (CI-4.1).
  - `build-node-sea.mjs` builds a Node 24 single executable application. Arguments: the
    connector folder, an output folder, esbuild's module, postject. Optionally a target system's
    `node` binary and keyring add-on, to cross-build.
- `tray/`: the Tauri 2 tray app and its per-user installer (CI-7). Rust in v2 waits on ADR-0035.
  - Regenerate the icons from DMW's symbol:
    `uv run --no-project connector/packaging/tray/icons/generate_tray_icons.py --preview <png>`.
  - Build: put the connector executable at
    `tray/src-tauri/binaries/dmw-connector-<target triple>.exe`, then run `tauri build` in
    `tray/` (Tauri CLI 2).
  - Test builds take their own identity: `tauri build --config <json>` with another
    `productName`, `identifier` and link scheme. They install silently into a scratch folder
    (`setup.exe /S /D=<folder>`), never into a real install's path.
  - The PoC starts the connector only with `DMW_TRAY_CONNECTOR_CONFIG` set.
