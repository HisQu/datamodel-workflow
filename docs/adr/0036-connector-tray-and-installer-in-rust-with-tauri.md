# ADR-0036: The connector's tray and installer are a thin Rust app on Tauri 2

- Status: Accepted by Johannes, 2026-10-27, late afternoon
  ([his words](../sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon):
  "Tauri is the right choice yes agree on all of them").
- Date: 2026-10-27
- Decider: Johannes
- Requirements: F47, F50 ([decisions-frontend.md](../decisions-frontend.md)); OB-Q1
  ([onboarding.md](../components/onboarding.md)); NFR "native and memory-light"
  (AGENTS.md `native-low-memory`).
- Evidence: [docs/plans/connector-installer.md](../plans/connector-installer.md) CI-2, CI-6, CI-7.
- Works with: [ADR-0005](0005-connector-in-typescript-with-acp.md) (the connector stays
  TypeScript on Node and stays the one owner of connector behaviour).

## Context

F47 asks for one installer a historian double-clicks, with no console and no administrator
rights. F50 asks for a tray icon that shows the connector's state by colour and offers its
actions. The installer must register a `dmw-connector://` link, start the connector at
sign-in, show notifications and take signed updates from DMW. The connector itself
becomes one Node 24 single executable (plan CI-3); it needs a small native shell around it.

## Options

1. **Tauri 2 (Rust).** Tray, per-user NSIS installer, autostart, deep links, single instance,
   notifications and a signed updater are all maintained official plugins. The PoC tray uses
   23 MB working set and 4.6 MB private memory. Adds Rust to v2.
2. **Go tray (`fyne-io/systray`) with NSIS or Inno, pkgbuild and AppImage.** Small, but DMW
   would write and keep the installer, updater, link and autostart code for three systems.
3. **Electron.** No new language, but ships a browser engine next to a tray icon.
4. **Rust without Tauri (`tray-icon`, `muda`).** Smaller still, but rebuilds Tauri's plugins.

## Decision

Option 1. The tray and installer are a Tauri 2 app in `connector/packaging/tray/`. The
tray is a thin launcher: it starts the connector, shows what the connector reports and
forwards what the person asks for. It decides no connector fact (pairing, agents, tools,
keys, status). Updates are signed with a key HisQu's release job holds (O-5), and the
update manifest comes from DMW's own release channel, the DMW server.

## Consequences

- v2 gains a Rust crate with its own tests (`cargo test` in `connector/packaging/tray/src-tauri`).
- Every gap the tray finds is a connector feature, built in `connector/src/`, never in Rust.
- macOS builds stay unsigned (Johannes, O-4, 27 Oct: "we just keep unsigned … i can go there
  when it becomes necessary"): Mac users allow the app once in System Settings › Privacy &
  Security. Windows builds are unsigned until the DFN/GÉANT code-signing certificate arrives.
- Updates are checked hourly by default (Johannes, 27 Oct: "at least as good update behaviour
  as t3 code"); the interval is a tray setting, and the check sits behind one seam
  (`updates.rs`) so the provider-updates research can change how it works.
- Tauri's Linux runtime needs WebKitGTK, and its tray needs AppIndicator support (on
  vanilla GNOME, the AppIndicator extension).
