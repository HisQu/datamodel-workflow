# Dedicated MVP 3 demo support

Local lifecycle and browser helpers for the fictional presentation instance at
`C:/Users/Johannes/Documents/DMW/.local/demo`. These scripts are specific to this
machine. They do not provision or seed a new installation.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/demo/demo.ps1 up
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/demo/demo.ps1 down
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/demo/demo.ps1 status
```

`demo.ps1` is the lifecycle entry point; do not launch `server.py`, `web.mjs` or
`pc.mjs` separately. Its registry checks PID and creation time, and a file lock
serializes starts/stops. Shutdown requests use a process-specific file; wrappers
close their services normally. On startup the script checks Mongo/RS ownership,
ports, server/web HTTP readiness and both connectors' current hub readiness.
It does not start Chromium, seed, reset, approve tools or run model turns.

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
`.local/demo/browser.command`. Never resubmit a completed model turn after an
observer timeout. Read its actual Thread state first.

See [presenter's walkthrough](../../docs/demo/mvp3/README.md) and
[findings/reset follow-up](../../docs/demo/mvp3/rehearsal-findings.md).
The snapshot/reset work is explicitly deferred until after the correction re-run;
the current used B state must remain intact meanwhile.
