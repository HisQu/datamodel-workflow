# Dedicated MVP 3 demo support

Local lifecycle and browser helpers for the fictional presentation instance at
`C:/Users/Johannes/Documents/DMW/.local/demo/ready`. These scripts are specific
to this machine and worktree. The immutable complete snapshot lives alongside
the instance at `.local/demo/ready-snapshot`.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/demo/demo.ps1 up
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/demo/demo.ps1 down
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/demo/demo.ps1 reset
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/demo/demo.ps1 status
```

`demo.ps1` is the lifecycle entry point; do not launch `server.py`, `web.mjs` or
`pc.mjs` separately. Its registry checks PID and creation time, and a file lock
serializes starts/stops. Shutdown requests use a process-specific file; wrappers
close their services normally. On startup the script checks Mongo/RS ownership,
ports, server/web HTTP readiness and both connectors' current hub readiness.
`reset` restores all four stopped volumes and the complete host/configuration
archives, recreates the RS containers to apply restored environment files, then
starts the instance. It never captures a new snapshot or calls a model. The
`snapshot` maintenance action captures once and refuses to overwrite an existing
snapshot. Hash failures refuse before stopping; a partial restore blocks ordinary
startup until a successful reset. Temporary volume helpers have owner labels,
memory limits and `--rm`; their image is the retained Mongo image's actual ID.

`server.py` disables the preparation-only in-memory mail helper unless explicitly
started with `--allow-email-confirmation`. `pc.mjs <pc1|pc2> pair` is a separate
preparation action; it requires real UI approval. Existing keys are scoped to the
unchanged canonical connector folder. `generate.py <dataset> <version>` downloads
the fictional release, adds the labelled shape fixture only to generator input,
then generates/installs configuration. It does not export the release or alter
its package. The fixture file and local settings must already exist.

`browser.mjs` / `submit.cjs` are the copied Playwright rehearsal harness, using one
headless Chromium with two isolated contexts. Playwright is installed under
`.local/demo/node_modules`. The harness takes a reviewed JavaScript action file;
it never automatically repeats an action. Stop it by writing `STOP` to
`.local/demo/ready/browser.command`. Never resubmit a completed model turn after an
observer timeout. Read its actual Thread state first.

See [presenter's walkthrough](../../docs/demo/mvp3/README.md) and
[findings/reset follow-up](../../docs/demo/mvp3/rehearsal-findings.md).
`prepare.py` records the one-time native seed/API/export operations. The two live
replacement extractions were run through the actual UI after the guideline changed;
this script does not run them. `bootstrap.py` prepares the approved model-only
envelope and labelled fixture shapes, without creating a DMW release.

Checks (with the demo running): `verify_ready.py` checks the prepared A point.
`test_snapshot_safety.py` uses only temporary fictional directories.
`probe_reset.py contaminate` is an explicit destructive **demo-only test**, after
capture: it creates and exports a real release, changes configuration/source and
adds markers in every persistence domain. Its `verify-removed` action plus
`verify_ready.py` must pass after `demo.ps1 reset`. Never run the contamination
probe as part of the presentation.
