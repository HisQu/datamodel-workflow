# DMW's gate toolchain on fleet hosts

DMW's gate jobs on the fleet scheduler (OWL-RS's) bring their own uv, Node and `just`. They are
installed in user space under `~/fleet/cache/dmw-gate/` on each Linux host, at the versions and
SHA-256 checksums pinned in [dmw-gate-toolchain.toml](dmw-gate-toolchain.toml). Nothing is
installed with sudo or as a system package, and no shell profile or anyone's PATH changes.

## What is installed

| Path below `~/fleet/cache/dmw-gate/` | Holds |
|---|---|
| `tools/<name>-<version>/` | the unpacked release of uv, Node and `just`, with the checked SHA-256 in `.dmw-sha256` |
| `bin/` | links to `uv`, `uvx`, `node`, `npm`, `npx`, `just`, and `python`/`python3` (uv's own Python) |
| `python/` | the Python the manifest names, installed by uv (never the host's `python3`) |
| `uv-cache/`, `npm-cache/`, `uv-tools/`, `xdg-cache/`, `xdg-data/` | caches that DMW jobs write |

Versions follow the repository: uv as CI pins it, Node 24 as CI and `scripts/local_setup.py`
require, `just` as the justfile is run with on the main PC. To change one, edit the manifest with
the checksum from the release's own checksum file (the manifest names each source), commit, and
run the install job again. No tool updates itself.

## How a job uses it

Install, or check that the pinned versions are in place (idempotent):

    sh scripts/fleet/install-toolchain.sh --dry-run   # prints every path, URL and checksum; changes nothing
    sh scripts/fleet/install-toolchain.sh install
    sh scripts/fleet/install-toolchain.sh status      # versions, uv's Python, folder size

A DMW job then puts the toolchain first on its own PATH and points uv's and npm's caches into the
folder, inside the job only:

    eval "$(sh scripts/fleet/install-toolchain.sh env)"

`prune` removes tool versions the manifest no longer names, then shrinks uv's and npm's caches
until the folder is near `cache_limit_mb` (about 1 GB). Run it as a job of its own.

## Uninstall

    rm -rf ~/fleet/cache/dmw-gate
