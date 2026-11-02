# DMW's gate toolchain on fleet hosts

DMW's gate jobs on the fleet scheduler (OWL-RS's) bring their own uv, Node and `just`. They are
installed in user space under `~/fleet/cache/dmw-gate/` on each Linux host, at the versions and
SHA-256 checksums of the `[[tool]]` entries in [versions.toml](../../versions.toml), the one file
that pins every DMW tool version. Nothing is
installed with sudo or as a system package, and no shell profile or anyone's PATH changes.

DMW's jobs, gates, sandbox walks and rehearsals alike, use `FLEET_OWNER`, else `t3:$T3CODE_THREAD_ID` when set, else the fleet's default owner behaviour (`gate_runner.fleet.owner`); a rehearsal needs one.

## What is installed

| Path below `~/fleet/cache/dmw-gate/` | Holds |
|---|---|
| `tools/<name>-<version>/` | the unpacked release of uv, Node and `just`, with the checked SHA-256 in `.dmw-sha256` |
| `bin/` | links to `uv`, `uvx`, `node`, `npm`, `npx`, `just`, and `python`/`python3` (uv's own Python) |
| `python/` | the Python versions.toml names, installed by uv (never the host's `python3`) |
| `uv-cache/`, `npm-cache/`, `uv-tools/`, `xdg-cache/`, `xdg-data/` | caches that DMW jobs write |
| `gate-snapshots/` | `just gate`'s snapshot slots in fleet jobs, with their installed packages (scripts/gate_runner/fleet.py); `prune` leaves them |

CI, the local setup and the fleet use the same versions; `just check` fails when a copy disagrees
with versions.toml. To change one, edit versions.toml with the checksum from the release's own
checksum file (the file names each source), commit, and run the install job again. No tool
updates itself.

## How a job uses it

Install, or check that the pinned versions are in place (idempotent):

    sh scripts/fleet/install-toolchain.sh --dry-run   # prints every path, URL and checksum; changes nothing
    sh scripts/fleet/install-toolchain.sh install
    sh scripts/fleet/install-toolchain.sh status      # versions, uv's Python, folder size

A DMW job then puts the toolchain first on its own PATH and points uv's and npm's caches into the
folder, inside the job only:

    eval "$(sh scripts/fleet/install-toolchain.sh env)"

`prune` removes tool versions versions.toml no longer names, then shrinks uv's and npm's caches
until the folder is near `cache_limit_mb` in the script (1 GB). Run it as a job of its own.

## Uninstall

    rm -rf ~/fleet/cache/dmw-gate
