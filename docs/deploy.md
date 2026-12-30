# Running DMW on a server

How to put DMW on a Linux server under its own domain, with https, full search and the
connector download. The stack is `compose.yaml` (web app, server, MongoDB as an authenticated
replica set with mongot) plus `compose.production.yml`, which takes every secret from the
installation's folder, and one front that ends https: Caddy (`compose.caddy.yml`), or the
server's own proxy when it already holds 80 and 443 (`compose.host-proxy.yml`, D-2). The last
section is a one-page guide for the people who use it.

```mermaid
flowchart LR
  Browser -- "https, wss" --> Caddy
  Connector["Connector on a person's PC"] -- "https, wss" --> Caddy
  Caddy --> Web["web (nginx: app, /api, /id)"]
  Web --> Server
  Server --> Mongo["mongo (replica set, auth)"]
  Mongo <--> Mongot["mongot (search)"]
```

## D-1 · What the server needs

- **Linux, x86_64**, such as Ubuntu 24.04, with a public IP address.
- **Docker Engine** with the compose plugin, version 2.24.4 or later (`docker compose version`).
- **git, just and uv** for the recipes: `just` 1.43 or later, `uv` 0.9 (it fetches Python 3.13
  by itself for the scripts). Without them, `python3 scripts/deploy_setup.py <command>` (Python
  3.12 or later, standard library only) runs the same steps as the `deploy-*` recipes.
- **Ports 80 and 443** open to the internet (443 over TCP and UDP), held by Caddy or by the
  server's own proxy. Nothing else is published.
- **Memory:** at least 8 GB, 16 GB for room. The limits per container:

  | Container | Limit | What it is |
  |---|---|---|
  | mongo | 3 GB | MongoDB 9.0, the database |
  | server | 2 GB | the DMW server |
  | mongot | 1 GB | MongoDB Search (Java), DMW's default search (F91, ADR-0034) |
  | web, caddy | 256 MB each | the app's nginx and the TLS proxy |

  Building the images on the server takes about 2 GB more for a few minutes. The dry run's
  measured use is in D-11.
- **Disk:** 20 GB to start: images about 3 GB, the full RG corpus with its search index a few
  GB, and backups. The server keeps `content.hosting.minimum_free_disk_bytes` free (2 GiB by
  default): below it, it takes on no sign-ups, members' projects or invitations, uploads,
  pushes or imports (accounts.md SU-1). On a host that redeploys on itself, set 4 GiB
  (4294967296): a redeploy pulls or builds new images (about 3 GB) while the old ones stay,
  and MongoDB's journal and checkpoints on the same Docker disk need about 1 GiB more.

## D-2 · DNS, TLS and the front

**With Caddy** (the default; nothing else on the server holds 80 and 443): point the domain's `A` record (and `AAAA` if the server has IPv6) at the server before the
first start. Caddy then gets a Let's Encrypt certificate by itself on the first request and
renews it. The ACME account's email address is the `tls` argument below. Keep the
`caddy-data` volume: it holds the certificates, and Let's Encrypt limits how often it issues
new ones.

Caddy redirects http to https, and forwards websockets (`wss://`) unchanged, which the
connector hub and the live Thread updates use.

**Behind the server's own proxy** (an nginx with certbot that already serves other sites on 80
and 443): no Caddy runs, the proxy keeps its certificate, and `web` is published on a loopback
address only. Configure with `--behind-proxy` instead of the ACME email (D-4):

```sh
just deploy-configure dmw.example.org --behind-proxy 127.0.0.1:3012
```

`deploy-check` refuses an address that isn't loopback: the network would reach `web` past the
proxy, its TLS and its client address. The origin stays `https://<domain>`. In the proxy's
server block for the domain (the `listen 443 ssl` one; leave certbot's lines and the http
redirect as they are):

```nginx
client_max_body_size 101m;              # /git/ pushes take up to 100 MiB

location / {
    proxy_pass http://127.0.0.1:3012;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $remote_addr;    # the client alone, never appended
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;           # wss: connector hub, live Threads
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 300s;                          # web allows 120 s on /api/, 300 s on /git/ and a checkpoint
    proxy_send_timeout 300s;
}

# A connector's tool output upload streams up to 1 GiB (threads.tools.maximum_streamed_upload_bytes;
# "Embed the corpus" at RG's size, about 964 MB): the same forward, with web's own cap and no buffering.
location /api/connector/tool-uploads/ {
    proxy_pass http://127.0.0.1:3012;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    client_max_body_size 1025m;
    proxy_request_buffering off;
    proxy_buffering off;
    client_body_timeout 300s;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
}

# Local folder uploads to a corpus's upload source stream up to 1 GiB (content.hosting.maximum_upload_bytes).
location ~ ^/api/corpora/[^/]+/source-imports$ {
    proxy_pass http://127.0.0.1:3012;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    client_max_body_size 1025m;
    proxy_request_buffering off;
    proxy_buffering off;
    client_body_timeout 300s;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
}
```

`web` trusts `X-Forwarded-For` only from the compose network's gateway, where connections to
the loopback port arrive (`frontend/nginx.conf`, `set_real_ip_from`), and sends HSTS when the
proxy says `X-Forwarded-Proto: https`. Then `nginx -t`, and only if it passes,
`systemctl reload nginx`.

## D-3 · Get the code onto the server

Pack the commit on a PC that has the repository and can read the pinned GTA
(`HisQu/GTA` over SSH), and copy it over. The archive carries the commit's tracked files and, in
`server/gta/`, the pinned GTA the server image installs for server keys, so the server needs no
GitHub access. A plain clone lacks `server/gta/`; `just deploy-check` refuses its image. It also
names its commit in `server/build.json`, which the server image carries, so the help menu's last
line says which commit runs and since when (F160); an image built from a clone names none.

It also carries, in `server/nrese/`, NRESE's server binary built from the OWL-RS commit
`versions.toml` pins, with its SHA-256, OWL-RS's two licence texts and `build.json` (ADR-0049
decision 4). The server image installs it in `/opt/nrese` once its SHA-256 holds. `just
nrese-artefact` builds it once per pin as a fleet job (about 8 minutes where the host lacks the
image) and keeps it on the PC that packs, in `~/fleet/cache/dmw-gate/nrese-artefacts/<pin>/`,
beside the build made before it on that PC. Run it whenever the pin moves: without the pin's
build, `just deploy-archive` refuses and names the command that builds it, `just nrese-artefact
<commit>` for an older commit whose build is gone. `versions.toml` records the binary's SHA-256
beside the pin, and both commands refuse a build with other bytes, naming both hashes; when the
pin moves, record the hash `just nrese-artefact` prints. So a commit packs to the same archive
on any PC and any day, whatever that PC's Git is set to (its line endings, say). The binary is built for x86-64-v3 (AVX2); `just
deploy-check` runs it in the built image and refuses a host whose CPU lacks that, in NRESE's own
words.

```sh
just nrese-artefact                       # once per NRESE pin, on the PC that packs
just deploy-archive                       # writes .local/dmw-<commit>.tar.gz
scp .local/dmw-<commit>.tar.gz you@server:
ssh you@server 'tar xzf dmw-<commit>.tar.gz'   # unpacks into dmw/
```

The live server's layout, written today by the orchestrator's `update-v2.sh` outside this
repository (package B moves it here): each commit in `<base>/code-<commit>`; `<base>/code`, a link
to the running one, repointed by each update; `<base>/code.previous`, a link to the one it replaced.

## D-4 · Configure

On the server, in the checkout:

```sh
just deploy-configure dmw.example.org admin@example.org
```

This writes the installation's folder, `.local/deploy` (set `DEPLOY_DIRECTORY` for another
place; keep it outside the checkout if you replace checkouts on upgrade). It holds:

| File | What |
|---|---|
| `deploy.env` | the domain, the front (Caddy with its TLS mode, or the loopback address behind the host's proxy), the ports; no secrets |
| `mongo.env`, `mongot.env` | MongoDB's root, DMW and mongot passwords and the replica set's key |
| `server/dmw.toml` | the server's configuration, from `deploy/dmw.toml` |
| `server/vault-kek` | the vault's key-encryption key |
| `connector-releases/` | the connector installers this server offers (D-8) |
| `project-files/` | files a project's settings name, such as RG's provenance mapping |
| `backups/` | what `just deploy-backup` writes |
| `retention.toml` | optional, written by hand: how many backups, code folders and archives stay (D-9); without it all stay |

Nothing secret is printed. Running it again keeps every secret and `dmw.toml`; edit
`dmw.toml` by hand afterwards. What it sets, beside the defaults
(`server/src/dmw/kernel/configuration_defaults.toml`):

- `threads.connector_hub.public_origin` and `data.identifiers.iri_base`: `https://<domain>`
  and `https://<domain>/id`. Choose the domain before the first export: published IRIs never
  change, and connectors sign the origin, so a new one means pairing them all again.
- `server.trusted_proxy_addresses`: `web`'s address in the compose network.
- `vault.key_encryption_key_file`: server keys and external connections are sealed with it.
- `accounts.first_administrator_setup_token`: used once, in D-6.
- Optional, commented out: the GitHub App (`[accounts.external_connections.github]`). Put its
  private key and client secret into `server/` as `github-app.pem` and `github-client-secret`;
  the configuration names the files, never their content.

Everything else keeps its default, among them secure session cookies
(`accounts.session_cookie.secure`) and no API docs (`server.api_documentation`); `deploy-check`
refuses a file that turns either off. Mail is off by default: administrators approve new accounts in the app. For Resend, add an
`[accounts.email]` table to `dmw.toml` (docs/distribution.md, "Mail is an installation
setting").

**Back up the folder offline now**, apart from the server. Without `vault-kek`, nothing the
vault sealed can be opened again.

## D-5 · Check and start

```sh
just deploy-check     # the files here, then the server's own loader inside the built image
just deploy-up        # builds, starts, waits until every container is healthy
```

`deploy-check` builds the server image and loads the configuration inside it, as the server's
user with the real mounts, so a wrong setting or an unreadable file shows up before anything
starts. `--host-only` skips the build. `deploy-up` builds the images on the server: the first
time takes about ten minutes.

## D-6 · The first administrator

```sh
just deploy-setup-token
```

Open `https://<domain>/setup`, enter the token, and create the administrator. Then close the
setup for good: set `first_administrator_setup_token = ""` in `server/dmw.toml` and run
`just deploy-restart server`.

The server installs the DMW library by itself at every start (ADR-0037).

## D-7 · Load projects

The loaders run on a PC with the development checkout and write through the server's API, so
nothing project-specific has to be on the server. Name the server to `deploy-load`, then the
loader's recipe and the administrator's email (they ask for the password):

```sh
just deploy-load https://dmw.example.org seed-rg-full admin@example.org
```

A loader writes only to a DMW on this PC, unless `deploy-load` names the server for that run
(F144): no agent, test or sandbox loads into a deployed server by mistake. A rehearsal reached
through `fleet forward` is on this PC, so `just origin=https://localhost:18443 seed-rg …` loads
it directly.

`seed-rg-full` loads all 72,696 RG entries (F92): it needs the RG data as in the root README's
RG step (`RG_DATA_DIRECTORY`, default `../components/RG_data`). It took about 37 minutes against
a local server; over the internet expect longer. `seed-rg` loads the 40-per-volume sample
instead. Other projects load the same way (`seed-text-corpus`, `seed-dmw-process-ontology`, or
`just load-project` from a source package).

A load also removes the Runs imported from recordings the seed retired (`retired_runs` in its
`seed.json`), unless people built on them, and prints `Retired Runs: <n> removed, <n> kept`.

**Into an existing corpus** a load imports only documents of the source commit the corpus
records: its import upserts by key, so another commit's documents would replace the texts under
everything made on them (F158). Before such a load, print what the server records, which writes
nothing: `just deploy-load https://dmw.example.org seed-rg-source admin@example.org`. If it
differs from `server/seed/rg/corpus/source.json`, the load refuses, naming both. A move someone
decided passes `--move-corpus-source` to the loader (`… seed-rg-full admin@example.org RG
--move-corpus-source`). Such a load touches the corpus and nothing else, and it needs the
project and its corpus to be there already. It proposes every document as one corpus change
set, keyed by the corpus, the target commit and the documents' digest, and stops. It prints the documents added, modified, removed
and unchanged, and its impact report: the anchors of results and examples on changed documents,
each unchanged, moved, changed or removed (Q-115). It writes nothing to the corpus's versions.
A curator reviews the change set in the app, then merges it or scraps it; scrapping undoes the
step. After the merge, the curator carries the unchanged and moved anchors forward in one
decision. The same command, run again, then records the new source; it imports nothing. It
records a source only when that keyed change set is merged: a corpus that already holds the
documents without such a merge is refused. A full source is proposed as the whole corpus, so
its removals are in the same review. Proposing all of RG took 52 s on a fleet host (30 Nov).
The deployed proxy waits 120 s for an answer. If the loader gets no answer, or two loads
overlap, running it again returns the same change set, never a second one. A loaded
project's items: a seed with a history replaces each item whose
content differs from the seed's (`REPLACE_CHANGED`), so the load also brings changed items, such
as a repinned ontology module, as its own reviewed change set.

After RG is loaded, give it its provenance mapping (docs/distribution.md, "Load RG
separately"): copy `server/seed/rg/provenance-mapping.toml` to the installation's
`project-files/rg/`, uncomment the table at the end of `dmw.toml` with the project ID the
loader printed, and run `just deploy-restart server`.

## D-8 · Offer the connector

People install the DMW Connector from the app's Connectors page; the server offers what is in
`connector-releases/` (docs/connector-release.md, RE-2, RE-3). Build the Windows release on a
Windows PC with the development checkout (or as a fleet job), sign it on the PC that holds the
updater key (RE-1), and copy it:

```sh
just connector-release                                   # writes .local/dmw/connector-releases/
just connector-release-sign .local/dmw/connector-releases/<version>
scp -r .local/dmw/connector-releases/* you@server:dmw/.local/deploy/connector-releases/
```

No restart is needed. Trays from 0.1.7 on find it within minutes and install it on Install, or
on Update on the Connectors page. Windows warns once at the first install, because the
installer is not code-signed yet (RE-4).

For Linux and macOS, run the same recipe on a Linux PC or a Mac (or in a Linux container with
Node and uv) and copy its files into the same version folder: it adds that system's package
and the install script (RE-7). Their browsers then see one command to copy,
`curl -fsSL https://<domain>/connector/install.sh | sh`; a system without a package is told
there is no installer for it yet.

| System | Installer | How it is built |
|---|---|---|
| Windows x64 | yes, NSIS without a code signature; updates signed with the updater key | `just connector-release` on a Windows PC (Rust, Node) or the release job's Windows leg, then `just connector-release-sign` |
| macOS Apple Silicon | not yet | only the `connector-release` job's macOS leg (GitHub, `macos-latest`), which has never run (GitHub Actions refused it for billing, 29 Oct); the connector's single executable is unverified on macOS |
| macOS Intel | no | no target in the release job |
| Linux x64 | no | `just package-connector` builds the executable on Linux, but no installer format exists and the release channel offers none |

People on a Mac or Linux PC still use everything in the browser, and work in Threads that a
Windows user's connector hosts: the agent runs on the host's PC for everyone in the Thread.

## D-9 · Backups, upgrades and rollback

```sh
just deploy-backup                   # backups/<time>/: the database and the server's files
just deploy-restore .local/deploy/backups/<time>
```

A backup stops the server for its few minutes, so the database and the server's files
(content repositories, the knowledge store) are one state. A restore first drops the DMW
database, so nothing made after the backup survives it. It does not copy the installation's
folder: keep that offline copy from D-4. mongot's index rebuilds itself from the database.
Copy the backups off the server; run `deploy-backup` from cron for a schedule. Because the
server is stopped, a backup never catches a Git-host mirror's state file half written: those
files are rewritten in place today (`content/git_host/mirror.py`, F102 S-04, fixed in CP-17).

**Upgrade:** take a backup, put the new commit's code in place (D-3), then `just deploy-check`
and `just deploy-up`. The data volumes stay.

**Upgrade stops.** A database from before groups as permission sets (any commit before
7957a4150) moves only at the start of 7957a4150: deploy that commit once, see it start, then
the commit you want. A later release refuses to start on such a database and names the stop
([accounts.md GS-10](components/accounts.md#gs-10--the-move-and-the-upgrade-stop)). This holds
after a restore too: a backup taken before its database moved (the live server's: before the
switch to 7957a4150 on 1 Nov 2026) goes through 7957a4150 again.

**Roll back:** put the previous commit's code back and `just deploy-up`. If the new version
changed stored data, also `just deploy-restore` the backup taken before the upgrade. A
library load that merged anything, even one that then failed, has changed stored data: restore the
backup.
A rehearsal with `--from` the deployed commit says beforehand whether that commit still reads
what the new one writes (D-12, "The way back").

**The deploy record.** Each deploy to live adds an annotated tag `deployed/<UTC time>` at the
commit it deployed, and never moves one: `python scripts/deployed_release.py tag <commit>`,
then `git push origin <the tag>`. The gate's upgrade tests start the newest such tag the tested
commit reaches as the previous release (`server/tests/api/previous_release.py`); without one
they fail and say so.

**The backups on the server are the only copies.** "Copy the backups off the server" above is
not done by any tool today: on datamodel.hisqu.de no backup of v2 has a copy elsewhere (15 Dec
2026), so a backup retention removes is gone.

### Retention

Each upgrade there leaves three things behind and nothing removes them by itself: a backup in
`backups/<time>` (about 1.3 GB on the live server in Dec 2026), the commit's code folder
`code-<commit>` beside the `code` link that names the running one (about 107 MB), and the
commit's archive `dmw-<commit>.tar.gz` in the folder the update runs from (about 16 MB).
Without `retention.toml` in the installation's folder, or without a kind's `keep_newest`, every
one of that kind stays.

```sh
just deploy-retain                                # dry run: what stays and why, what goes, its digest
just deploy-retain --yes --approved <digest>      # removes that list, only if it is still the same
just deploy-retain --verify                       # also reads each kept backup whole (gzip test)
```

The dry run prints, per kind, how many stay and why (newest, first of its month, named, running,
previous, this command's own code, incomplete, kept but not restorable), each one that stays (a
backup with the sizes of both archives, so a hollow one shows), then
each one that goes with its size, the total and the list's digest. It saves that list in
`retention-dry-run.txt`. `--yes --approved <digest>` removes only when the list computed now has
that digest; otherwise it names what changed and removes nothing. `--yes` without a digest is
refused in one line, before anything is listed, unless `retention.toml` says
`unattended = true`: only then may an update call it after a deploy without a person reading the
list.

```toml
# <installation>/retention.toml
unattended = false                 # true: `--yes` without --approved (after each deploy)

[backups]                          # always <installation>/backups
keep_newest = 10
keep_first_of_month = true
keep_named = ["20261029T060016Z"]  # made by hand; never removed, not counted
minimum_archive_bytes = 100000     # 0 by default: no size floor

[code]
folder = "/home/hisqu/dmw-v2"      # the folder that holds the `code` link
keep_newest = 5
keep_named = ["code-7957a4150..."] # the upgrade stop's commit, full name

[archives]
folder = "/root/dmw-switch"
keep_newest = 5
keep_named = ["dmw-7957a4150....tar.gz"]
```

What stays, for each kind:

- the newest `keep_newest` that nothing else keeps; a backup counts by the time in its name,
  a code folder and an archive by their modification time;
- with `keep_first_of_month`, the oldest complete one of each calendar month (UTC), so the
  history thins out and does not vanish;
- each name in `keep_named`, which must exist: a name not found refuses the run;
- a backup that lacks `mongo.archive.gz` or `server-data.tar.gz`, or has one empty: it is
  incomplete, may still be being written, never goes and does not count;
- a backup the rule would keep with an archive smaller than `minimum_archive_bytes`, or, with
  `--verify`, one whose archives do not read whole as gzip, stays as "kept, not restorable"; it
  does not count, and the next one is kept in its place. A gzip test alone passes a hollow
  backup (an empty tar compresses to a valid gzip of a few hundred bytes); the size floor
  catches it. Choose it well below the smallest real archive the installation has: read the
  sizes on the dry run's "stays" lines. On the live server the smallest real archive is the
  first database dump, about 1 MB (29 Oct 2026; the server's files were 108 MB then), so 100 KB
  (100000) is far below it and far above a hollow archive;
- the code folder `code` names (running), the one `code.previous` names (the rollback's) and the
  one the command runs from. Without a `code.previous` link to a code folder beside it, no code
  folder goes, and the run says so. Retention refuses when `code` is not a link to an existing
  `code-<commit>` folder beside it.

It acts only in the installation that deploy.env's `DEPLOY_DIRECTORY` names, only in each kind's
one folder, and only on names the deploy gives (`yyyymmddThhmmssZ` that is a real time,
`code-<commit>`, `dmw-<commit>.tar.gz`); every other entry is left alone and links are never
followed. Each removal is one exact path, checked again right before it goes; before a code
folder goes, `code` and `code.previous` are read again, and a folder they now name stops the run.
It holds the installation's `deploy.lock` from the first look to the last removal and refuses
while another holds it. An update holds that lock for its whole run; the retention it calls
goes on under the update's hold through `DEPLOY_LOCK_FD`, the update's open descriptor of the
same file. A refused run removes nothing.

`--verify` reads every backup the rule keeps whole: about 140 MB/s of archive on a desktop CPU,
so with the recommended values (10 newest and about 3 monthly, 1.3 GB each, 17 GB) two to four
minutes. That is why it is an option: use it on a run a person reads, not after every deploy;
`backup-v2.sh` already gzip-tests each new backup.

Recommended values, and why:

- **10 backups and the first of each month.** A restore after an upgrade needs the backup taken
  just before it, the newest; ten more cover a fault that shows a day or two and several deploys
  later. The monthly ones keep a history at about 1.3 GB a month. A backup from before 1 Nov 2026
  goes through 7957a4150 again (the upgrade stop above): keep that commit's code folder and
  archive by name, so it does not depend on rebuilding it from Git.
- **5 code folders**, besides the running and the rollback one: a rollback needs only the one
  `code.previous` names. The others allow going back further by hand (point `code` at the folder
  and `just deploy-up`); `update-v2.sh` itself needs the commit's archive even when the folder
  exists.
- **5 archives**: `update-v2.sh` refuses a commit whose archive is gone, so these are the commits
  it can go back to without packing the archive again on a PC.

Run it after an upgrade has passed its checks, never before or during one; a failed retention
does not undo the upgrade.

## D-10 · Logs and everyday commands

```sh
just deploy-logs                     # every container, followed
just deploy-logs server caddy        # some of them
just deploy-down                     # stop; the data volumes stay
```

The server writes structured log lines; a configuration it refuses names the setting and
stops with exit code 2. Containers restart by themselves after a crash or a reboot.
The server, web and Caddy log to the host's journal (Docker's `journald` driver, tagged with the
container's name), so their logs outlive a deploy that recreates them and keep the journal's
own limits; the host needs systemd-journald. `just deploy-logs` reads the current containers;
an earlier one's lines, such as a problem report's reference from before a deploy, are in
`journalctl CONTAINER_NAME=<name>-server-1 --since "<time>"` (`<name>` is DEPLOY_NAME).

## D-11 · Dry run on a PC (28 Oct 2026)

This setup ran on a Windows PC with Docker Desktop (16 CPUs, 33 GB for Docker), with Caddy's
own CA on `https://localhost:18443`, at commit `3e5172743`:

| Step | Result |
|---|---|
| `deploy-up` | all five containers healthy after 41 s (images cached; a first build takes minutes) |
| `deploy-check` | passes, the server's loader inside the image included |
| First administrator, `/setup` | created over https |
| `seed-rg-full` | the RG library (since F63, RG's own items), all of RG (72,696 prepared lines) and the saved runs; the last, clean run took 14 minutes, the corpus import about 12 more |
| First search after the load | 41 s while mongot builds its index; then 0.1 s per search |
| Connector | paired over https, `ready` over wss, project workspaces fetched over `/git/` |
| One Codex turn in a new Thread | answered in 6 s |

Memory at its highest, with RG loaded and searched: mongo 861 MB, server 760 MB, mongot
567 MB, Caddy and web about 20 MB each; about 2.2 GB in all, well under the limits.

**After loading RG, run one search** (any word, in the app's search) before people arrive, so
nobody waits for mongot's first index build.

## D-12 · Rehearse a deploy

Before a deploy, rehearse the commit as a fleet job on a sandbox host:

```sh
FLEET_OWNER=t3:<your thread> just deploy-rehearse <commit> --from <deployed commit> --hours 0
FLEET_OWNER=t3:<your thread> just deploy-rehearse <commit>      # held 2 h for clients
```

A rehearsal that a deploy waits on names that deploy, `--decides "batch 8 deploy: W-22 shape 3"`:
it then ranks with merge gates (the fleet's deploy-check class), as a sandbox walk with
`--decides` does.

It submits one fleet job (`scripts/deploy_rehearse.py`) with one step, on a Linux host that may
build images. The step writes an installation for `localhost` with Caddy's own CA on
`https://localhost:18443` (loopback only) and starts the production stack, every container
labelled with the job and capped as the job declares to the fleet. That stack keeps production's
fixed network and ports, so the fleet runs one rehearsal per host (kind `dmw.sandbox-deploy`),
a held one included; another waits for the host or takes a free one.

The job has its machine to itself (`class` exclusive): it starts once everything else there has
ended, and nothing else starts there until it ends, its hold included, so hold one only as long as
it is used. When the host's Docker doesn't answer the fleet's check in time (exit 125), the fleet
runs the rehearsal again from its start, twice at most; `fleet why <job>` names each earlier attempt.

**Stored data.** With `--from <deployed commit>`, the step first proves the deploy on a
disposable copy of the deployed shape: that commit's own `deploy_setup.py` writes the
installation, its stack starts, a world is staged on it (`--stage tests.e2e.<world>`, a
`staged-over-api:` world of that commit's own, or else Ada, Konrad and Ada's fictional Runs: a
saved one with notes, a closed one, one waiting on its person step and one whose Workflow
completed). The default world also has two projects of Ada's for the DMW library, one pinning
the version before its latest and one pinning none; the old stack restarts, and its start
leaves them its "Pin the DMW library" offers, as its release does (`deploy_rehearsal_library`).
It then stops with its volumes kept. Then the commit's own `deploy_setup.py check
--host-only` must pass on that installation and its stack starts on those volumes. Its
`recover` must log that it wrote, in its shape, every Thread record and every turn record the old
stack stored in an older one, and none may be left in an older one (both stacks' records counted by shape inside
their own server container); each staged Run's line in the Runs list must equal its overview,
and every person staged must sign in. Each library project must pin the latest DMW library,
with no offer waiting, and an offer the old stack left must be merged by the installation with
a reason naming that version (ADR-0037 Amendment 3). On the old stack Ada also imports a
small corpus and searches it until it finds; on the new one, right after its start, each search
of it must answer within 10 s, while the index is being prepared or after, and find the same
document within 300 s (`deploy_rehearsal_search`; the search guide's SG-8). A package that changes stored data proves
its migration so; the job fails when any of these fails, and `logs/check.log` holds the check's
lines.

**The way back.** With the default world, the commit's stack then writes once more (Ada stages
her kinds of Run again), stops with its volumes kept, and the old stack starts on them. The old
stack reads what both wrote: each staged Run's list line, every staged person's sign-in, and
the library projects' pages (reads only: an older release offers no newer library). Then the
commit's stack starts again. `summary.json`'s `way_back` names the old commit, and `reads` is
true or lists the failing reads, the old stack failing to start among them; `logs/check.log`
says the same. The verdict fails nothing: until a release must declare what an older one cannot
read, it is reported for the deploy's acceptance (D-14) (`deploy_rehearsal_way_back`).

**Holding it.** Once up, the stack is held for `--hours` (default 2; 0: not at all) or until
`fleet cancel <job>`, and each container's memory is sampled every 30 s. Clients reach it after
`fleet forward <job> 18443 --local 18443`. When it ends, the stack goes with its volumes and
built images, and `fleet results <job> --to <folder>` brings back `summary.json` (the outcome,
each phase, each container's peak), `ready.json`, Caddy's root certificate `caddy-root.crt`,
the staged people (`seed/`) and the logs.

**A certificate no public authority signed** (a rehearsal's, or any self-signed or internal
CA) must be trusted by every client, or agents run without DMW's tools: they reach
`/api/mcp` themselves, and Codex's `mcp__dmw__startup` fails. A Let's Encrypt certificate
needs none of this. Set these where the connector runs (`dmw-connector run`); it passes the
first two on to agents:

- `SSL_CERT_FILE`: a bundle of the public roots **and** the CA, never the CA alone, which
  would replace the roots and cut agents off from their providers ("invalid peer certificate:
  UnknownIssuer"). Codex and Python (the seed loaders) read it. In PowerShell:

  ```powershell
  Get-Content "C:/Program Files/Git/usr/ssl/certs/ca-bundle.crt", "caddy-root.crt" |
      Set-Content -Encoding ascii bundle.pem
  ```

  In a POSIX shell: `cat <public roots> caddy-root.crt > bundle.pem`.
- `NODE_EXTRA_CA_CERTS`: the CA alone; Node adds it to its roots (the connector, Claude Code).
- `GIT_SSL_CAINFO`: the bundle, for workspace sync and the seed loaders' pushes.

Browsers trust it by flag or import. Rehearsed on 28 Oct: with these, a Codex turn called
`mcp.dmw.search_memories` and finished in 15 s.

## D-13 · Bringing DMW v1's accounts over

Where DMW v1 ran before, its user accounts move into v2 once, after the first administrator
exists (D-6). The v1 export (`users.v1.jsonl`, one canonical-EJSON user per line) comes from
v1's database while v1 still runs; on datamodel.hisqu.de the server transition's S-2 writes
it. Then, on the server:

```sh
python3 scripts/deploy_setup.py --directory <folder> compose exec -T server     dmw-import-v1-accounts < users.v1.jsonl
```

It prints counts only. Each v1 user becomes an active member with the same email and password
(v2 rehashes it at the first sign-in) and no project memberships; add people to projects in
the app. People sign in with their email: v2 takes no username. An email v2 holds already,
the administrator's say, is left as it is, so a second run imports nothing twice
(carry-over CO-15).

## D-14 · Accepting a deploy, with the server kept clean

Nothing automated touches a deployed server: no test, check, walk or sandbox, and no test
account lives there. Johannes, 2 Nov 2026 (F144): "the autoamted sandbox tests need to make
sure they don't actuallyconnect to the productio ndatabase or clutter anything. i would like
that neforced please".

A deploy is accepted on:

- its commit's gate;
- its commit's rehearsal (D-12, with `--from` the deployed commit when stored data changes), and
  on that rehearsal the journey walk: fictional people sign in, open RG (loaded as D-7 says),
  walk each screen's journeys in `docs/intent-map.md` and set a picture. The rehearsal runs the
  build that is deployed: its images, `compose.production.yml` and the Caddy front with its CSP;
- the projects loaded onto the server (D-7);
- a person's own look at the server.

**This narrows F114** (29 Oct), where the journey walk ran on the deployed server as a fictional
user: since F144 it runs on the rehearsal of the same commit, and the server keeps no test
account. Provisional (2 Nov), awaiting Johannes's word.

What enforces it:

| Where | Guard |
|---|---|
| The tests' MongoDB | `scripts/mongo_search.py` marks the mongod of each disposable stack it starts; the tests use a MongoDB only once they have read that mark (`server/tests/mongo_databases.py`), and stop the run otherwise. |
| Loaders and staged worlds | They write to a DMW on this PC; a server elsewhere only through `just deploy-load` (D-7). |
| Walks and browser checks | The walk driver and the checks take only an origin on this PC, and a walk's goto stays on it (`frontend/scripts/disposableTarget.mjs`). |
| Names | `just check-production-host` fails when a test, script or walk names the production server; its one allowlist is `scripts/production_host.toml`. |

## D-15 · Counting use

`dmw-usage-counts` prints aggregate numbers about named projects as one JSON object: corpus
documents, own items (and of them the process definitions) and the library items used, Runs
(and of them the imported ones), change sets by what happened to them (and of them the
installation's system changes and the replayed ones), change sets with a failing check on a
checked version, accepted extraction results and their statements whose provenance rebuilds
to what was recorded. Each number's definition is in the docstrings of
its owner's counter (`content/services/project/project_counts.py`,
`threads/persistence/run_counts.py`, `data/knowledge/services/result_counts.py`). It prints
no title, text, account or ID: a project is named only by the alias given for it, and the
others are a count.

It only reads. It runs in a container of its own, from the server's image, with the server's
volumes mounted read-only and its own memory limit; it reads the server's configuration
file, so no credential passes through the command line. It refuses to start when the
content repositories are writable, every database call goes through a view that refuses
writes, and it stops itself at `--deadline` seconds (default 600). The image must hold the
command: a deploy at or after the commit that added it. On the server, in the deploy
checkout:

```sh
S=$(python3 scripts/deploy_setup.py --directory <folder> compose ps -q server)
docker run --rm --label dmw.owner=usage-counts --memory 1g --cpus 1 --pids-limit 128 \
  --read-only --tmpfs /tmp --volumes-from "$S:ro" --network "container:$S" \
  -e DMW_LOCAL_CONFIGURATION_FILE=/run/secrets/dmw/dmw.toml \
  --entrypoint dmw-usage-counts "$(docker inspect -f '{{.Image}}' "$S")" \
  --project <alias>=<project ID> --project <alias>=<project ID> --deadline 600
```

The output names the deployed commit (`commit`, from the image's build file). A failure prints
`{"error": {"category": ...}}` and nothing else.

Before the library retires items, `--item <item ID>` (repeatable) adds `item_users`: of the
projects no alias names, how many use any of the items, and per item ID how many use it. A
project uses an item not its own when its own items pin it, its bindings run or bind it, or one
of its Runs was started from it; the library that holds the items is not counted. The output
holds those numbers and the item IDs given, no project.

## Guide for historians

**1 · Your account.** Open the address you were given (`https://…`). Choose **Create
account**, enter your name, email and a password. An administrator approves it; then sign in.

**2 · Install the DMW Connector (Windows only for now).** It runs the AI agents on your own
PC, with your own logins; they never reach the server in readable form. On a Mac or a Linux PC
there is no connector yet: skip steps 2 to 4, and work in a Thread that a colleague with
Windows hosts (step 5 works the same there). In the app, open **Connectors** and choose
**Download DMW Connector … for Windows**. Windows says "Windows protected your PC": choose
**More info**, then **Run anyway**. It installs for you alone, without administrator rights.

**3 · Connect this PC.** On the Connectors page choose **Connect this PC**. The connector asks
whether to connect to the server; say yes, and approve it in the browser page that opens. The
page then lists your PC with its agents and whether each is **ready**, **not installed** or
**not logged in**.

**4 · Your agent.** Claude Code or Codex needs your own subscription login once: the
connector's setup offers to install the agent, then to sign in with it. Its status turns
**ready**.

**5 · Start a Workflow.** Pick the project, open a document or a Workflow, and choose **Start**
(or **Start a Thread with this document**). In the Thread, **Runs with** names the agent and
LLM; choose one of your PC's agents there if none is chosen yet. The agent works on your PC; you follow it in the Thread, answer its questions, and
review what it proposes. Keep the connector running while you work.
