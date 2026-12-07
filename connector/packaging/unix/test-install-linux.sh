#!/usr/bin/env bash
# The Linux install script end to end, in disposable containers (docs/connector-release.md RE-7).
# A fictional DMW server (MongoDB, and the server and web images built from this checkout)
# offers a Linux release. A fictional person, ada, on an Ubuntu with systemd and GNOME Keyring:
#   1. installs the connector with the one command, without a terminal, and the server approves it;
#      runs the library's Python merge_rankings tool, with no host uv or Python;
#   2. runs it again in a terminal: an upgrade in place that keeps the pairing and asks the setup's questions;
#      then, once revoked while running and once while stopped, runs it again to pair anew (#233);
#   3. removes it all with --uninstall.
# It also checks that a connector path the server doesn't know is a 404, never the web app's page.
#
# Usage: bash connector/packaging/unix/test-install-linux.sh [release folder]
#   Without a folder, build the committed checkout's Linux release in a limited container.
#   <release folder>: `current` and `<version>/` with a linux-x86_64 package and the install
#   script, as `just connector-release` writes them on Linux.
# Resources carry dmw.owner=connector-install-test and the run's ID; inside a gate run, the
# gate run's labels (scripts/docker_labels.py). They go on every exit.
set -euo pipefail

# The gate run's labels let it clean up even when its process supervisor terminates Bash
# before EXIT traps can run.
read -ra gate_labels <<<"${DMW_TEST_DOCKER_LABELS:-}"
extra_labels=()
for gate_label in "${gate_labels[@]}"; do
    extra_labels+=(--label "$gate_label")
done

[ $# -le 1 ] || { echo "Usage: $0 [release folder]" >&2; exit 2; }
release_folder=${1:-}
if [ -n "$release_folder" ]; then
    [ -f "$release_folder/current" ] || { echo "No current in $release_folder" >&2; exit 2; }
    release_folder=$(cd "$release_folder" && pwd)
fi
repository=$(cd "$(dirname "$0")/../../.." && pwd)
run="dmw-install-test-$(date +%s)"
label=(--label dmw.owner=connector-install-test --label "dmw.run=$run" "${extra_labels[@]}")
work=$(mktemp -d)
started=$SECONDS
origin=http://127.0.0.1:8080
log_lines=200 log_line_width=1000
export MSYS_NO_PATHCONV=1

# Docker on Windows takes Windows paths for its mounts.
host_path() {
    if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi
}

# The server and the web run attached in the background, their output in $work from the first line:
# one that fails at once is gone at once (--rm), and that copy is what is left of its log.
followers=()
start_logged() {
    local service=$1; shift
    docker run --rm --log-driver local "${label[@]}" --name "$run-$service" "$@" >"$work/$service.log" 2>&1 &
    followers+=("$!")
    wait_for 60 "the $service container starts" docker container inspect "$run-$service"
}

cleanup() {
    local code=$?
    # A failed run shows why in its own output: the server's and the web's last log lines, each
    # line capped, before their containers go with the run.
    if [ "$code" -ne 0 ]; then
        for service in server web; do
            printf '\n== The last %s log lines of %s\n' "$log_lines" "$run-$service"
            if docker container inspect "$run-$service" >/dev/null 2>&1; then
                docker logs --tail "$log_lines" "$run-$service" 2>&1
            else
                tail -n "$log_lines" "$work/$service.log" 2>/dev/null
            fi | cut -c "1-$log_line_width" || true
        done
    fi
    for container in "$run-client" "$run-web" "$run-server" "$run-mongo"; do
        peak=$(docker exec "$container" cat /sys/fs/cgroup/memory.peak 2>/dev/null || true)
        printf 'METRIC %s peak_memory_bytes=%s\n' "$container" "${peak:-unavailable}"
    done
    printf 'METRIC packaged-install wall_seconds=%s exit_code=%s\n' "$((SECONDS-started))" "$code"
    docker rm -f "$run-build" "$run-client" "$run-web" "$run-server" "$run-mongo" >/dev/null 2>&1 || true
    # The attached runs end with their containers; their files go with $work.
    wait ${followers[@]+"${followers[@]}"} 2>/dev/null || true
    docker network rm "$run" >/dev/null 2>&1 || true
    docker image rm "$run-server" "$run-web" "$run-client" "$run-builder" >/dev/null 2>&1 || true
    rm -rf "$work"
}
trap cleanup EXIT

step() { printf '\n== %s\n' "$*"; }
pass() { printf 'PASS %s\n' "$*"; }
fail() { printf 'FAIL %s\n' "$*" >&2; exit 1; }

in_client() { docker exec -i "$run-client" "$@"; }
# A command as ada in her session: her user bus, her keyring, her systemd user manager.
as_ada() {
    in_client runuser -u ada -- env HOME=/home/ada USER=ada LOGNAME=ada SHELL=/bin/bash \
        XDG_RUNTIME_DIR=/run/user/1001 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1001/bus \
        PATH=/usr/local/bin:/usr/bin:/bin "$@"
}
api() { in_client curl -sS -H "Authorization: Bearer $token" "$@"; }
online() { api -fsS "$origin/api/connectors" | grep -q '"online": *true'; }

wait_for() {
    local seconds=$1 description=$2; shift 2
    for _ in $(seq "$seconds"); do "$@" >/dev/null 2>&1 && return 0; sleep 1; done
    fail "$description within $seconds s"
}

# The committed tree as a tar, or the named paths of it. Git's archive gives canonical bytes on
# Windows too (wheel hashes must not depend on core.autocrlf). The gate already runs a committed
# snapshot.
committed_tar() {
    if [ ! -f "$repository/.gate-tracked-files" ]; then
        (cd "$repository" && git archive HEAD "$@")
    elif [ $# -gt 0 ]; then
        tar -C "$repository" -cf - "$@"
    else
        tar -C "$repository" --null -T "$repository/.gate-tracked-files" -cf -
    fi
}
# A stage of this folder's Dockerfile, from the committed files it copies: Docker's cache reuses
# it until they change.
build_stage() {
    committed_tar connector/packaging/unix/Dockerfile versions.toml scripts/fleet/install-toolchain.sh |
        docker build -q "${label[@]}" -f connector/packaging/unix/Dockerfile --target "$1" -t "$2" - >/dev/null
}

built_without_git_wheels=0
if [ -z "$release_folder" ]; then
    built_without_git_wheels=1
    step "Build this checkout's Linux release in a disposable limited container"
    release_folder=$work/releases
    mkdir "$release_folder"
    build_stage builder "$run-builder"
    # The checkout goes in on stdin and the release comes out on stdout as a tar, which this
    # script unpacks: the release belongs to whoever runs it, even when the build is killed (no
    # mount a root container could leave root-owned files in). The build's own output goes to stderr.
    # No tester gets this build, and the container can't reach the Git packages' repositories, so
    # it may lack their wheels (RE-2); the library tool below pins none of them.
    committed_tar | docker run -i --rm --log-driver local "${label[@]}" --name "$run-build" --memory 3g --cpus 2 \
        "$run-builder" bash -ec '
            mkdir /build /release
            tar -C /build -xf -
            cd /build
            eval "$(sh scripts/fleet/install-toolchain.sh env)"
            just connector-release /release --without-git-wheels >&2
            printf "METRIC release-build peak_memory_bytes=%s\n" "$(cat /sys/fs/cgroup/memory.peak)" >&2
            tar -C /release -cf - .
        ' | tar -C "$release_folder" -xf -
fi

step "Images from this checkout"
docker build -q "${label[@]}" -t "$run-server" "$(host_path "$repository/server")" >/dev/null
docker build -q "${label[@]}" -t "$run-web" "$(host_path "$repository/frontend")" >/dev/null
build_stage client "$run-client"
mongo_image=$(sed -n '/^name = "mongo"$/,/^digest/{s/^digest = "\(.*\)"$/mongo@\1/p}' "$repository/versions.toml")

step "The server image reads the library it ships, at its default setting"
docker run --rm --log-driver local "${label[@]}" --memory 1g --cpus 1 "$run-server" python -c '
from dmw.kernel.config.loader import load_settings
from dmw.seeding.dmw_library import ShippedDmwLibrary
ShippedDmwLibrary.read(load_settings(local_configuration_file=None).server.dmw_library_seed_directory)'
pass "the image's own library reads"

step "The DMW library as it ships now, without its history"
# This test needs one shipped library tool, merge_rankings. Replaying the library's history took
# about 450 s of each packaged gate (gate report, 7 Dec 2026); the server-library shard tests
# that history (server/tests/api/test_dmw_library_history.py). The server installs this copy.
mkdir "$work/library"
committed_tar server/seed/library | tar -C "$work/library" --strip-components 3 -xf -
rm -r "$work/library/history"
sed -i '/^  "history": "history",$/d' "$work/library/seed.json"
if grep -q '"history"' "$work/library/seed.json"; then fail "the library copy's seed.json still names its history"; fi

step "A fictional DMW server offering the release"
mkdir "$work/config"
cat >"$work/config/dmw.toml" <<EOF
[server]
dmw_library_seed_directory = "/srv/dmw/library"
[mongo]
connection_url = "mongodb://$run-mongo:27017/?directConnection=true"
[content]
search_engine = "sqlite_fts5"
[accounts]
first_administrator_setup_token = "fictional-setup-token-of-the-install-test"
[accounts.session_cookie]
secure = false
[threads.connector_hub]
public_origin = "$origin"
release_folder = "/srv/dmw/connector-releases"
[data.identifiers]
iri_base = "$origin/id"
EOF
docker network create "${label[@]}" "$run" >/dev/null
# As the disposable stacks of scripts/mongo_search.py: its nofile limit (server/tests/setup/
# test_mongo_search.py pins the two together) and data in tmpfs, so no unlabelled volume is left.
docker run -d --rm --log-driver local --ulimit nofile=64000:64000 "${label[@]}" \
    --tmpfs /data/db --tmpfs /data/configdb \
    --name "$run-mongo" --network "$run" --memory 1g --cpus 1 "$mongo_image" \
    mongod --bind_ip_all --replSet rs0 >/dev/null
wait_for 60 "MongoDB starts" docker exec "$run-mongo" mongosh --quiet --eval 'db.runCommand({ping: 1})'
docker exec "$run-mongo" mongosh --quiet --eval "rs.initiate({_id: 'rs0', members: [{_id: 0, host: '$run-mongo:27017'}]})" >/dev/null
start_logged server --network "$run" --network-alias server --memory 2g --cpus 2 \
    -v "$(host_path "$work/config"):/config:ro" -v "$(host_path "$release_folder"):/srv/dmw/connector-releases:ro" \
    -v "$(host_path "$work/library"):/srv/dmw/library:ro" \
    -e DMW_LOCAL_CONFIGURATION_FILE=/config/dmw.toml "$run-server"
start_logged web --network "$run" --memory 256m --cpus 1 "$run-web"
# ada's PC shares the web container's network, so the server is at its loopback origin.
docker run -d --rm --log-driver local "${label[@]}" --name "$run-client" --network "container:$run-web" --privileged --cgroupns=private \
    --tmpfs /run --tmpfs /run/lock --memory 2g --cpus 2 "$run-client" >/dev/null
wait_for 120 "the server answers through the web container" in_client curl -fsS "$origin/api/health/live"

step "The connector paths belong to the server, never to the web app"
status=$(in_client curl -s -o /dev/null -w '%{http_code} %{content_type}' "$origin/connector/nothing-here.sh")
case $status in
    404\ *html*) fail "/connector/nothing-here.sh: $status" ;;
    404\ *) pass "/connector/nothing-here.sh is $status" ;;
    *) fail "/connector/nothing-here.sh: $status" ;;
esac
headers=$(in_client curl -fsS -D - -o /dev/null "$origin/connector/install.sh" | tr -d '\r')
grep -qi '^content-type: text/x-shellscript' <<<"$headers" || fail "install.sh content type: $headers"
{ [ "$(grep -ci '^cache-control:' <<<"$headers")" = 1 ] && grep -qi '^cache-control: no-cache$' <<<"$headers"; } || fail "install.sh caching: $headers"
# Read whole, then searched: `grep -q` stops at its match, and under pipefail a later write into
# the closed pipe (SIGPIPE, exit 141) would fail a script that names this server.
script=$(in_client curl -fsS "$origin/connector/install.sh")
grep -qx "server_origin='$origin'" <<<"$script" || fail "install.sh names another server: $(grep '^server_origin=' <<<"$script")"
pass "install.sh is a shell script, never cached, naming $origin"

step "ada's session: systemd user manager, session bus, unlocked GNOME Keyring"
in_client loginctl enable-linger ada
wait_for 60 "ada's user bus" in_client test -S /run/user/1001/bus
as_ada sh -c 'printf fictional-keyring-password | gnome-keyring-daemon --unlock --components=secrets --daemonize >/dev/null'
wait_for 20 "the Secret Service on ada's bus" as_ada busctl --user status org.freedesktop.secrets

step "1. Install with the one command, no terminal"
as_ada sh -c "cd && curl -fsSL $origin/connector/install.sh | sh" </dev/null >"$work/install.log" 2>&1 &
installer=$!
wait_for 180 "the pairing code" grep -q '^Code: ' "$work/install.log"
code=$(sed -n 's/^Code: //p' "$work/install.log")
in_client curl -fsS -H 'Content-Type: application/json' -o /dev/null "$origin/api/accounts/first-administrator" \
    -d '{"setup_token": "fictional-setup-token-of-the-install-test", "email": "ada.admin@example.invalid", "password": "fictional-password-of-the-install-test", "display_name": "Ada Admin"}'
token=$(in_client curl -fsS -H 'Content-Type: application/json' "$origin/api/accounts/sessions" \
    -d '{"email": "ada.admin@example.invalid", "password": "fictional-password-of-the-install-test", "transport": "bearer"}' |
    sed -n 's/.*"session_token": *"\([^"]*\)".*/\1/p')
[ -n "$token" ] || fail "no session for the fictional administrator"
api -fsS -o /dev/null -X POST "$origin/api/connectors/device-authorizations/$code/approve"
wait "$installer" || { cat "$work/install.log"; fail "the install script failed"; }
cat "$work/install.log"
grep -q '^The connector runs now' "$work/install.log" || fail "the service didn't start"
if grep -q 'Start it with' "$work/install.log"; then fail "pair told ada to start the connector the script starts"; fi
as_ada systemctl --user is-active --quiet dmw-connector.service || fail "dmw-connector.service isn't active"
as_ada test -L /home/ada/.local/bin/dmw-connector || fail "no dmw-connector in ada's .local/bin"
as_ada grep -q 'added by the DMW Connector' /home/ada/.profile || fail "ada's .local/bin isn't added to PATH"
[ -n "$(as_ada secret-tool search --all service dmw-connector-device 2>&1)" ] || fail "the device key isn't in ada's keyring"
wait_for 60 "the connector online on the server" online
connector_id=$(api -fsS "$origin/api/connectors" | grep -o '"connector_id": *"[^"]*"' | head -1 | sed 's/.*"\([^"]*\)"$/\1/')
pass "installed, paired as $connector_id, running as a systemd user service, online"

step "1b. The installed connector runs a real library Python tool without host uv or Python"
as_ada sh -ec 'for program in uv python python3; do
    if command -v "$program"; then echo "Unexpected host runtime: $program" >&2; exit 1; fi
done'
docker cp "$(host_path "$repository/connector/packaging/unix/library-tool-check.py")" "$run-server:/tmp/library-tool-check.py"
docker exec "$run-server" python /tmp/library-tool-check.py start "$connector_id"
# A PC's tool approval is Automatic until its owner sets it in the web app (Johannes, 3 Nov
# 18:47): the new tool version runs without a prompt, and nothing on this PC waits for an answer.
docker exec "$run-server" python /tmp/library-tool-check.py finish
as_ada sh -ec '/home/ada/.local/bin/dmw-connector tools list | grep -q "No tool waits for your approval."'
# No toolchain or developer checkout is mounted on the client; the downloaded uv is its own.
as_ada sh -ec 'find /home/ada/.local/share/dmw -path "*/tool-programs/*/uv" -type f | grep -q .'
pass "installed library tool, unasked under Automatic, pinned uv and managed Python, with no developer runtime"

step "1c. A reviewed package this release lacks: named with its remedy, repaired, then the tool's refusal once (#206, #207)"
# Only a release built here is known to lack embedding (--without-git-wheels), as 0.1.10 did;
# a given one may carry it.
if [ "$built_without_git_wheels" = 1 ]; then
    docker exec "$run-server" python /tmp/library-tool-check.py package-start "$connector_id"
    docker exec "$run-server" python /tmp/library-tool-check.py package-finish 1 not_carried
    docker exec "$run-server" python /tmp/library-tool-check.py package-run 2 python 0
    docker exec "$run-server" python /tmp/library-tool-check.py package-finish 2 no_python
    # The remedy the step names: the PC's owner gives the reviewed wheel a folder in find_links.
    as_ada grep -q '^\[tool_runtimes.python\]' /home/ada/.config/dmw/connector/connector.toml && fail "connector.toml already has a [tool_runtimes.python] table"
    as_ada mkdir -p /home/ada/reviewed-wheels
    committed_tar connector/packaging/carried-wheels/embedding-0.5.1-py3-none-any.whl |
        as_ada tar -x --strip-components 3 -C /home/ada/reviewed-wheels
    as_ada sh -ec 'printf "\n[tool_runtimes.python]\nfind_links = [\"/home/ada/reviewed-wheels\"]\n" >>/home/ada/.config/dmw/connector/connector.toml'
    as_ada systemctl --user restart dmw-connector.service
    # The old session may still count as online for a moment; the step goes to the new one.
    for _ in $(seq 30); do online || break; sleep 1; done
    wait_for 60 "the restarted connector online" online
    docker exec "$run-server" python /tmp/library-tool-check.py package-run 3 package 0
    docker exec "$run-server" python /tmp/library-tool-check.py package-finish 3 completed
    docker exec "$run-server" python /tmp/library-tool-check.py package-run 4 package 1
    docker exec "$run-server" python /tmp/library-tool-check.py package-finish 4 refused
    pass "the missing package named with its remedy, a setup step named, the repaired start, the refusal once"
else
    echo "Skipped: the given release may carry embedding."
fi

step "2. Run it again in a terminal: an upgrade in place that asks about the agents"
# script gives the command a terminal. ada answers each question once it shows, as a person
# does: a terminal drops what is typed before a program reads it.
as_ada sh -c 'cat >/tmp/answer-in-a-terminal.sh' <<EOF
mkfifo /tmp/answers
script -qec "sh -c 'cd && curl -fsSL $origin/connector/install.sh | sh'" /dev/null </tmp/answers >/tmp/upgrade.log 2>&1 &
exec 3>/tmp/answers
for question in 'Download Claude Code' 'Download Codex'; do
    for _ in \$(seq 120); do grep -q "\$question" /tmp/upgrade.log && break; sleep 1; done
    sleep 1
    printf 'n\n' >&3
done
wait \$!
EOF
as_ada sh /tmp/answer-in-a-terminal.sh || { as_ada cat /tmp/upgrade.log; fail "the second run failed"; }
as_ada cat /tmp/upgrade.log | tr -d '\r' >"$work/upgrade.log"
cat "$work/upgrade.log"
grep -q "Already paired with $origin as $connector_id" "$work/upgrade.log" || fail "the second run paired again"
grep -q 'Download Claude Code with the connector' "$work/upgrade.log" || fail "the setup didn't ask about Claude Code"
grep -q 'Claude Code: not downloaded' "$work/upgrade.log" || fail "the answer about Claude Code wasn't kept"
as_ada systemctl --user is-active --quiet dmw-connector.service || fail "dmw-connector.service isn't active after the upgrade"
wait_for 60 "the connector online again" online
[ "$(api -fsS "$origin/api/connectors" | grep -o '"connector_id"' | wc -l)" = 1 ] || fail "a second connector was paired"
pass "upgraded in place, the same pairing, asked about the agents, online again"

# The one command without a terminal; the server approves the code it shows. $1: its log.
install_and_approve() {
    as_ada sh -c "cd && curl -fsSL $origin/connector/install.sh | sh" </dev/null >"$1" 2>&1 &
    installer=$!
    wait_for 180 "a new pairing code" grep -q '^Code: ' "$1"
    api -fsS -o /dev/null -X POST "$origin/api/connectors/device-authorizations/$(sed -n 's/^Code: //p' "$1")/approve"
    wait "$installer" || { cat "$1"; fail "the install script failed"; }
    cat "$1"
    grep -q '^The connector runs now' "$1" || fail "the service didn't start"
    wait_for 60 "the connector online again" online
}

step "2b. Revoked in the web app: the one command pairs this PC again (#233)"
api -fsS -o /dev/null -X DELETE "$origin/api/connectors/$connector_id"
service_stopped() { ! as_ada systemctl --user is-active --quiet dmw-connector.service; }
wait_for 60 "the revoked connector's service to stop" service_stopped
install_and_approve "$work/repair.log"
grep -q "The server ended this PC's pairing (revoked in the web app); pairing again." "$work/repair.log" || fail "the installer didn't say why it paired again"
# The server's list keeps the revoked PC; the new one is the one this run paired.
connector_id=$(sed -n 's/^Paired\. Connector ID \(.*\)\.$/\1/p' "$work/repair.log")
[ -n "$connector_id" ] || fail "the installer didn't pair a new connector"
pass "the revoked pairing was replaced, the service runs, online"

step "2c. Revoked while stopped: the refusal at the service's start recovers the same way"
as_ada systemctl --user stop dmw-connector.service
api -fsS -o /dev/null -X DELETE "$origin/api/connectors/$connector_id"
install_and_approve "$work/refused-at-start.log"
grep -q "Already paired with $origin as $connector_id" "$work/refused-at-start.log" || fail "the stopped connector didn't know of its revocation yet"
grep -q "The server ended this PC's pairing" "$work/refused-at-start.log" || fail "the refusal at start didn't lead to a new pairing"
connector_id=$(sed -n 's/^Paired\. Connector ID \(.*\)\.$/\1/p' "$work/refused-at-start.log")
[ -n "$connector_id" ] || fail "the installer didn't pair a new connector"
pass "a refusal at the service's start paired this PC again, the service runs, online"

step "2d. Another server active: this server's command makes it the active one again (F118, 26 Nov)"
# As if ada had paired with a second DMW since: listed in her configuration and active.
as_ada sh -ec 'printf "\n[[servers]]\norigin = \"https://other-dmw.example.invalid\"\n" >>/home/ada/.config/dmw/connector/connector.toml
printf "{\"server_origin\": \"https://other-dmw.example.invalid\"}" >/home/ada/.local/share/dmw/connector/active-server.json'
as_ada sh -c "cd && curl -fsSL $origin/connector/install.sh | sh" </dev/null >"$work/active.log" 2>&1 || { cat "$work/active.log"; fail "the install script failed"; }
cat "$work/active.log"
grep -q "Already paired with $origin as $connector_id" "$work/active.log" || fail "the kept pairing wasn't kept"
as_ada grep -q "\"server_origin\": *\"$origin\"" /home/ada/.local/share/dmw/connector/active-server.json || fail "$origin isn't the active server"
grep -q '^The connector runs now' "$work/active.log" || fail "the service didn't start"
wait_for 60 "the connector online again" online
pass "this server's install command made it the active one; the service serves it, online"

step "3. Remove it all"
as_ada sh -c "cd && curl -fsSL $origin/connector/install.sh | sh -s -- --uninstall" >"$work/uninstall.log" 2>&1 ||
    { cat "$work/uninstall.log"; fail "--uninstall failed"; }
cat "$work/uninstall.log"
for gone in /home/ada/.local/share/dmw-connector /home/ada/.local/bin/dmw-connector /home/ada/.config/systemd/user/dmw-connector.service \
    /home/ada/.config/dmw /home/ada/.local/share/dmw; do
    if as_ada test -e "$gone"; then fail "$gone is still there"; fi
done
if as_ada grep -q 'added by the DMW Connector' /home/ada/.profile; then fail "the PATH line is still in ada's .profile"; fi
if as_ada systemctl --user is-active --quiet dmw-connector.service; then fail "dmw-connector.service still runs"; fi
[ -z "$(as_ada secret-tool search --all service dmw-connector-device 2>&1)" ] || fail "the device key is still in the keyring"
pass "program, link, service, PATH line, configuration, data and keys removed"

printf '\nAll steps passed.\n'
