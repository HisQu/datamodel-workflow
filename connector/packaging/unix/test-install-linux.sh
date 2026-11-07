#!/usr/bin/env bash
# The Linux install script end to end, in disposable containers (docs/connector-release.md RE-7).
# A fictional DMW server (MongoDB, and the server and web images built from this checkout)
# offers a Linux release. A fictional person, ada, on an Ubuntu with systemd and GNOME Keyring:
#   1. installs the connector with the one command, without a terminal, and the server approves it;
#      runs the library's Python merge_rankings tool, with no host uv or Python;
#   2. runs it again in a terminal: an upgrade in place that keeps the pairing and asks the setup's questions;
#   3. pairs anew with --re-pair and denies it: the PC keeps its pairing, unchanged, and connects with it again;
#   4. is revoked in the web app while its connector is stopped: a normal run says so and claims nothing online;
#   5. runs it again: the revoked pairing pairs anew, approved, and the new connector ID connects;
#   6. pairs anew with --re-pair and approves it: another connector ID connects, nothing uninstalled;
#   7. removes it all with --uninstall.
# Each run says it is connected only as the connector itself says (C1-F4). Before all that, the
# script's own decisions run against stand-ins (test-install-script.sh), launchd's included.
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
# Whether the server has this connector ID online: its part of the list, up to the next connector.
connector_online() {
    api -fsS "$origin/api/connectors" | sed 's/"connector_id"/\n&/g' | grep "^\"connector_id\": *\"$1\"" | grep -q '"online": *true'
}

wait_for() {
    local seconds=$1 description=$2; shift 2
    for _ in $(seq "$seconds"); do "$@" >/dev/null 2>&1 && return 0; sleep 1; done
    fail "$description within $seconds s"
}

# A run of the install script as ada, without a terminal, in the background: <log name> [options].
start_install() {
    local name=$1; shift
    as_ada sh -c "cd && curl -fsSL $origin/connector/install.sh | sh -s -- $*" </dev/null >"$work/$name.log" 2>&1 &
    installer=$!
}
# The code the run shows to approve, once it shows it.
pairing_code() {
    wait_for 180 "the pairing code" grep -q '^Code: ' "$work/$1.log"
    sed -n 's/^Code: //p' "$work/$1.log"
}
# The run's exit code, once it ended; a run that doesn't end within <seconds> fails the test.
run_ends_within() {
    local seconds=$1 name=$2 code=0
    wait_for "$seconds" "the $name run ends" eval "! kill -0 $installer"
    wait "$installer" || code=$?
    cat "$work/$name.log"
    return "$code"
}
# The connector ID a run said it is connected as, from the connector's own line.
connected_as() { sed -n "s|^Connected to $origin as \(.*\)\.$|\1|p" "$work/$1.log"; }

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

step "The install script's own decisions, against stand-ins (systemd and launchd)"
bash "$repository/connector/packaging/unix/test-install-script.sh"

if [ -z "$release_folder" ]; then
    step "Build this checkout's Linux release in a disposable limited container"
    release_folder=$work/releases
    mkdir "$release_folder"
    build_stage builder "$run-builder"
    # The checkout goes in on stdin and the release comes out on stdout as a tar, which this
    # script unpacks: the release belongs to whoever runs it, even when the build is killed (no
    # mount a root container could leave root-owned files in). The build's own output goes to stderr.
    committed_tar | docker run -i --rm --log-driver local "${label[@]}" --name "$run-build" --memory 3g --cpus 2 \
        "$run-builder" bash -ec '
            mkdir /build /release
            tar -C /build -xf -
            cd /build
            eval "$(sh scripts/fleet/install-toolchain.sh env)"
            just connector-release /release >&2
            printf "METRIC release-build peak_memory_bytes=%s\n" "$(cat /sys/fs/cgroup/memory.peak)" >&2
            tar -C /release -cf - .
        ' | tar -C "$release_folder" -xf -
fi

step "Images from this checkout"
docker build -q "${label[@]}" -t "$run-server" "$(host_path "$repository/server")" >/dev/null
docker build -q "${label[@]}" -t "$run-web" "$(host_path "$repository/frontend")" >/dev/null
build_stage client "$run-client"
mongo_image=$(sed -n '/^name = "mongo"$/,/^digest/{s/^digest = "\(.*\)"$/mongo@\1/p}' "$repository/versions.toml")

step "A fictional DMW server offering the release"
mkdir "$work/config"
cat >"$work/config/dmw.toml" <<EOF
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
in_client curl -fsS "$origin/connector/install.sh" | grep -qx "server_origin='$origin'" || fail "install.sh names another server"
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
connector_id=$(api -fsS "$origin/api/connectors" | grep -o '"connector_id": *"[^"]*"' | head -1 | sed 's/.*"\([^"]*\)"$/\1/')
# The run says it is connected from the connector's own record of its hub, not from the service.
[ "$(connected_as install)" = "$connector_id" ] || fail "the run didn't say it is connected as $connector_id"
grep -q "^Started the connector's service" "$work/install.log" || fail "the service didn't start"
if grep -q 'Start it with' "$work/install.log"; then fail "pair told ada to start the connector the script starts"; fi
as_ada systemctl --user is-active --quiet dmw-connector.service || fail "dmw-connector.service isn't active"
as_ada test -L /home/ada/.local/bin/dmw-connector || fail "no dmw-connector in ada's .local/bin"
as_ada grep -q 'added by the DMW Connector' /home/ada/.profile || fail "ada's .local/bin isn't added to PATH"
[ -n "$(as_ada secret-tool search --all service dmw-connector-device 2>&1)" ] || fail "the device key isn't in ada's keyring"
wait_for 60 "the connector online on the server" connector_online "$connector_id"
pass "installed, paired as $connector_id, running as a systemd user service, connected as it says"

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
[ "$(connected_as upgrade)" = "$connector_id" ] || fail "the upgrade didn't say it is connected as $connector_id"
as_ada systemctl --user is-active --quiet dmw-connector.service || fail "dmw-connector.service isn't active after the upgrade"
wait_for 60 "the connector online again" connector_online "$connector_id"
[ "$(api -fsS "$origin/api/connectors" | grep -o '"connector_id"' | wc -l)" = 1 ] || fail "a second connector was paired"
pass "upgraded in place, the same pairing, asked about the agents, connected again as it says"

step "3. --re-pair, denied in the browser: the pairing stays as it was and connects again"
pairing_file=$(as_ada find /home/ada/.local/share/dmw -name pairing.json)
[ "$(wc -l <<<"$pairing_file")" = 1 ] || fail "expected one pairing.json: $pairing_file"
configuration_file=/home/ada/.config/dmw/connector/connector.toml
kept_before=$(as_ada sha256sum "$pairing_file" "$configuration_file")
start_install re-pair-denied --re-pair
code=$(pairing_code re-pair-denied)
api -fsS -o /dev/null -X POST "$origin/api/connectors/device-authorizations/$code/deny"
if run_ends_within 60 re-pair-denied; then fail "a denied re-pair ended as if it paired"; fi
grep -q 'This PC keeps the pairing it had' "$work/re-pair-denied.log" || fail "the denied re-pair didn't say the pairing stays"
if grep -q '^Connected to' "$work/re-pair-denied.log"; then fail "a denied re-pair said it is connected"; fi
[ "$(as_ada sha256sum "$pairing_file" "$configuration_file")" = "$kept_before" ] || fail "the denied re-pair changed the pairing or the configuration"
as_ada systemctl --user is-active --quiet dmw-connector.service || fail "the connector didn't run again after the denied re-pair"
wait_for 60 "the same connector online again" connector_online "$connector_id"
pass "denied, ended within its deadline: pairing and configuration byte for byte, the same connector online again"

step "4. Revoked in the web app while the connector was stopped: a normal run claims nothing online"
as_ada systemctl --user stop dmw-connector.service
api -fsS -o /dev/null -X DELETE "$origin/api/connectors/$connector_id"
start_install revoked-unseen
if run_ends_within 180 revoked-unseen; then fail "a run with a revoked pairing ended as if it were connected"; fi
# This PC can't know a revocation it never saw: the pairing stays, the connector learns it on connecting.
grep -q "Already paired with $origin as $connector_id" "$work/revoked-unseen.log" || fail "the run didn't keep the pairing it can't know is revoked"
grep -q "^Not connected to $origin: " "$work/revoked-unseen.log" || fail "the run didn't say it isn't connected"
grep -q 'Run the same command again to pair this PC anew' "$work/revoked-unseen.log" || fail "the run didn't name the way back"
if grep -Eq '^Connected to|^Done\.' "$work/revoked-unseen.log"; then fail "the run claimed a connection"; fi
if as_ada systemctl --user is-active --quiet dmw-connector.service; then fail "the refused connector still runs"; fi
pass "the refusal reported, the way back named, nothing claimed online, the refused service stopped"

step "5. Run it again: the revoked pairing pairs anew and connects"
start_install known-ended
code=$(pairing_code known-ended)
api -fsS -o /dev/null -X POST "$origin/api/connectors/device-authorizations/$code/approve"
run_ends_within 180 known-ended || fail "the run after the revocation failed"
new_id=$(connected_as known-ended)
[ -n "$new_id" ] && [ "$new_id" != "$connector_id" ] || fail "the run didn't connect a new connector ID ($new_id)"
wait_for 60 "the new connector online" connector_online "$new_id"
pass "paired anew as $new_id, connected as it says"

step "6. --re-pair approved: another connector ID connects, nothing uninstalled"
start_install re-pair-approved --re-pair
code=$(pairing_code re-pair-approved)
api -fsS -o /dev/null -X POST "$origin/api/connectors/device-authorizations/$code/approve"
run_ends_within 180 re-pair-approved || fail "the approved re-pair failed"
replacement_id=$(connected_as re-pair-approved)
[ -n "$replacement_id" ] && [ "$replacement_id" != "$new_id" ] || fail "the re-pair didn't connect another connector ID ($replacement_id)"
wait_for 60 "the replacement online" connector_online "$replacement_id"
# The connector's data stays: the uv it downloaded in 1b is still there.
as_ada sh -ec 'find /home/ada/.local/share/dmw -path "*/tool-programs/*/uv" -type f | grep -q .' || fail "the re-pair removed the connector's data"
pass "paired anew as $replacement_id without an uninstall, connected as it says"

step "7. Remove it all"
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
