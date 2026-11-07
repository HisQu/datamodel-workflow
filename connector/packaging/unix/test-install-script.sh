#!/usr/bin/env bash
# The install script's own decisions, with stand-ins for everything around it (docs/connector-release.md
# RE-7, C1-F4): the download (curl), the system (uname, id, getconf, sysctl), systemd and launchd
# (systemctl, launchctl) and the packaged connector, whose answers each case scripts. It checks what
# the script asks the service manager and the connector, in which order, what it reports and how it
# exits. No network, no containers, a few seconds; test-install-linux.sh runs it first and then the
# real thing.
#
# Usage: bash connector/packaging/unix/test-install-script.sh
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
root=$(mktemp -d "${TMPDIR:-/tmp}/dmw-install-script-test.XXXXXX")
trap 'rm -rf "$root"' EXIT
origin=http://dmw.example.invalid
version=9.9.9
shell_under_test=$(command -v dash || command -v sh)
failures=0
# The line install.sh adds to a shell's startup file, as it writes it.
path_line=$(sed -n "s/^path_line='\(.*\)'\$/\1/p" "$here/install.sh")

# The script as the server serves it: its origin and version written in.
sed -e "s|^server_origin=.*|server_origin='$origin'|" -e "s|^release_version=.*|release_version='$version'|" \
    "$here/install.sh" >"$root/install.sh"

mkdir "$root/stubs" "$root/package"
cat >"$root/stubs/curl" <<'EOF'
#!/bin/sh
# curl -fsSL -o <file> <url>: the release's files from the case's folder.
cp "$STUB_RELEASE/${4##*/}" "$3"
EOF
cat >"$root/stubs/uname" <<'EOF'
#!/bin/sh
case $1 in -s) echo "$STUB_OS" ;; -m) [ "$STUB_OS" = Darwin ] && echo arm64 || echo x86_64 ;; esac
EOF
cat >"$root/stubs/id" <<'EOF'
#!/bin/sh
echo 1000
EOF
cat >"$root/stubs/getconf" <<'EOF'
#!/bin/sh
echo "glibc 2.39"
EOF
cat >"$root/stubs/sysctl" <<'EOF'
#!/bin/sh
echo 0
EOF
# systemd: the unit's state in $STUB_STATE/service; `none` is a PC without a user session.
cat >"$root/stubs/systemctl" <<'EOF'
#!/bin/sh
[ "$STUB_SERVICE_MANAGER" = systemd ] || exit 1
state=$(cat "$STUB_STATE/service")
for argument in "$@"; do last=$argument; done
case "$2" in
    show-environment | daemon-reload | enable) exit 0 ;;
    disable) echo "systemctl disable $last" >>"$STUB_STATE/calls"; echo inactive >"$STUB_STATE/service" ;;
    is-active) [ "$state" = active ] ;;
    restart | start) echo "systemctl $2 $last" >>"$STUB_STATE/calls"; echo active >"$STUB_STATE/service" ;;
    stop)
        echo "systemctl stop $last" >>"$STUB_STATE/calls"; echo inactive >"$STUB_STATE/service"
        # Ctrl+C while the stop waits: the shell gets it too, and systemd finishes the stop.
        if [ -f "$STUB_STATE/interrupt-stop" ]; then kill -INT "$PPID"; exit 130; fi ;;
    *) exit 0 ;;
esac
EOF
cat >"$root/stubs/launchctl" <<'EOF'
#!/bin/sh
[ "$STUB_SERVICE_MANAGER" = launchd ] || exit 1
state=$(cat "$STUB_STATE/service")
case "$1" in
    print) [ "$state" = active ] ;;
    bootout) [ "$state" = active ] || exit 3; echo "launchctl bootout" >>"$STUB_STATE/calls"; echo inactive >"$STUB_STATE/service" ;;
    bootstrap) echo "launchctl bootstrap" >>"$STUB_STATE/calls"; echo active >"$STUB_STATE/service" ;;
esac
EOF
# The packaged connector: `pair` takes the next of the case's exit codes, `status --wait-connected`
# the case's; each call is logged with the service's state at that moment.
cat >"$root/package/dmw-connector" <<'EOF'
#!/bin/sh
case "$1" in
    help) exit 0 ;;
    pair)
        echo "connector $* (service $(cat "$STUB_STATE/service"))" >>"$STUB_STATE/calls"
        code=$(head -n 1 "$STUB_STATE/pair-codes")
        sed -i '1d' "$STUB_STATE/pair-codes"
        case $code in
            0) case " $* " in *" --if-not-paired "*) [ -f "$STUB_STATE/healthy" ] && echo "Already paired with $2 as old-id." && exit 0 ;; esac
               echo new-id >"$STUB_STATE/connector-id"
               echo "Paired. Connector ID new-id." ;;
            1) echo "The pairing was denied in the browser." ;;
            2) echo "Could not reach $2: fetch failed" >&2 ;;
            75) echo "The connector for $2 is running (process 4242). Stop it, then pair again." >&2 ;;
            interrupt) kill -INT "$PPID"; exit 130 ;;
        esac
        exit "$code" ;;
    agents) echo "connector agents $2" >>"$STUB_STATE/calls" ;;
    status)
        echo "connector $* (service $(cat "$STUB_STATE/service"))" >>"$STUB_STATE/calls"
        code=$(cat "$STUB_STATE/wait-code")
        case $code in
            0) echo "Connected to http://dmw.example.invalid as $(cat "$STUB_STATE/connector-id")." ;;
            1) echo "Not connected to http://dmw.example.invalid: revoked; pair again." ;;
            3) echo "Not connected within $3 s: Can't reach dmw.example.invalid. The connector tries again by itself." ;;
        esac
        exit "$code" ;;
    # The eraser's exit codes (connector.md "As built: one Windows root and one eraser"): 0 complete,
    # 3 partial, 1 declined, 2 refused. The case's code is in $STUB_STATE/forget-code.
    forget)
        echo "connector $* (service $(cat "$STUB_STATE/service"))" >>"$STUB_STATE/calls"
        code=$(cat "$STUB_STATE/forget-code")
        case $code in
            0) echo "Deleted. Revoke this PC in the web app as well: http://dmw.example.invalid." ;;
            3) echo "Deleted what it could; some things stay. Revoke this PC in the web app as well: http://dmw.example.invalid."
               echo "- Keys in the keychain (dmw-connector-device): it can't be reached. Run this again once it can." ;;
            2) echo "Stop the running connector first." >&2 ;;
        esac
        exit "$code" ;;
esac
EOF
chmod 755 "$root"/stubs/* "$root/package/dmw-connector"

# Each case: a fresh home, a release for its system, the service in its state, the connector's answers.
#   run_case <name> <Linux|Darwin> <systemd|launchd|none> <service state> <pair codes> <wait code> [healthy] [interrupt-stop] [installed] [forget=<code>] -- [script options]
# `installed`: the connector is already in the home, as an earlier run left it. `forget=<code>`: forget's exit code.
run_case() {
    name=$1 os=$2 manager=$3 service_state=$4 pair_codes=$5 wait_code=$6
    shift 6
    healthy=no interrupt_stop=no installed=no forget_code=0
    while [ $# -gt 0 ] && [ "$1" != -- ]; do
        case $1 in
            healthy) healthy=yes ;;
            interrupt-stop) interrupt_stop=yes ;;
            installed) installed=yes ;;
            forget=*) forget_code=${1#forget=} ;;
            *) echo "unknown case option $1" >&2; exit 2 ;;
        esac
        shift
    done
    if [ "${1:-}" = -- ]; then shift; fi
    case_root="$root/cases/$name"
    mkdir -p "$case_root/home" "$case_root/state" "$case_root/release"
    platform=$([ "$os" = Darwin ] && echo darwin-aarch64 || echo linux-x86_64)
    package="dmw-connector-$version-$platform.tar.gz"
    tar -czf "$case_root/release/$package" -C "$root/package" dmw-connector
    # The release's own layout, "<hash>  <name>"; some sha256sum builds mark binary mode with "*".
    printf '%s  %s\n' "$(sha256sum "$case_root/release/$package" | cut -d ' ' -f 1)" "$package" >"$case_root/release/SHA256SUMS"
    echo "$service_state" >"$case_root/state/service"
    : >"$case_root/state/calls"
    tr ' ' '\n' <<<"$pair_codes" >"$case_root/state/pair-codes"
    echo "$wait_code" >"$case_root/state/wait-code"
    echo old-id >"$case_root/state/connector-id"
    [ "$healthy" = no ] || touch "$case_root/state/healthy"
    [ "$interrupt_stop" = no ] || touch "$case_root/state/interrupt-stop"
    echo "$forget_code" >"$case_root/state/forget-code"
    if [ "$installed" = yes ]; then
        # As install.sh lays it out: the version's folder, `current`, the command's link and the PATH line.
        mkdir -p "$case_root/home/.local/share/dmw-connector/$version" "$case_root/home/.local/bin"
        cp "$root/package/dmw-connector" "$case_root/home/.local/share/dmw-connector/$version/"
        ln -s "$version" "$case_root/home/.local/share/dmw-connector/current"
        ln -s "$case_root/home/.local/share/dmw-connector/current/dmw-connector" "$case_root/home/.local/bin/dmw-connector"
        printf '%s\n' "$path_line" >"$case_root/home/.profile"
    fi
    case_failed=no
    set +e
    env -i HOME="$case_root/home" PATH="$root/stubs:/usr/bin:/bin" STUB_OS="$os" STUB_SERVICE_MANAGER="$manager" \
        STUB_STATE="$case_root/state" STUB_RELEASE="$case_root/release" \
        "$shell_under_test" "$root/install.sh" "$@" </dev/null >"$case_root/output" 2>&1
    exit_code=$?
    set -e
    calls=$(cat "$case_root/state/calls")
    output=$(cat "$case_root/output")
    final_service=$(cat "$case_root/state/service")
}

problem() {
    printf 'FAIL %s: %s\n' "$name" "$1" >&2
    if [ "$case_failed" = no ]; then
        printf -- '--- calls:\n%s\n--- output:\n%s\n---\n' "$calls" "$output" >&2
        failures=$((failures + 1))
    fi
    case_failed=yes
}
expect_exit() { [ "$exit_code" = "$1" ] || problem "exit $exit_code, expected $1"; }
expect_calls() { [ "$calls" = "$1" ] || problem "calls differ from: $1"; }
expect_said() { grep -qF -- "$1" <<<"$output" || problem "didn't say: $1"; }
expect_not_said() { if grep -qF -- "$1" <<<"$output"; then problem "said: $1"; fi; }
expect_service() { [ "$final_service" = "$1" ] || problem "service $final_service at the end, expected $1"; }
# The program, its command's link and its PATH line: all still there (yes) or all gone (no).
expect_installed() {
    local home="$case_root/home"
    if [ "$1" = yes ]; then
        [ -x "$home/.local/share/dmw-connector/current/dmw-connector" ] || problem "the program went"
        [ -L "$home/.local/bin/dmw-connector" ] || problem "the command's link went"
        grep -qxF -- "$path_line" "$home/.profile" || problem "the PATH line went"
    else
        [ ! -e "$home/.local/share/dmw-connector" ] || problem "the program stayed"
        [ ! -L "$home/.local/bin/dmw-connector" ] || problem "the command's link stayed"
        if grep -qxF -- "$path_line" "$home/.profile"; then problem "the PATH line stayed"; fi
    fi
}
passed() { if [ "$case_failed" = no ]; then printf 'PASS %s\n' "$name"; fi; }

# Always this script's server: with several configured, the active one may be another (Sol r1 S2).
wait_call="connector status --wait-connected 90 --server $origin (service active)"

# --- systemd ---

run_case healthy-upgrade Linux systemd active 0 0 healthy
expect_exit 0
expect_calls "connector pair $origin --if-not-paired --no-run-hint (service active)
connector agents setup
systemctl restart dmw-connector.service
$wait_call"
expect_said "Already paired with $origin as old-id."
expect_said "Connected to $origin as old-id."
expect_said "Done."
passed

run_case known-ended-pairs-anew Linux systemd inactive 0 0
expect_exit 0
expect_calls "connector pair $origin --if-not-paired --no-run-hint (service inactive)
connector agents setup
systemctl restart dmw-connector.service
$wait_call"
passed

run_case re-pair-approved Linux systemd active 0 0 -- --re-pair
expect_exit 0
expect_calls "systemctl stop dmw-connector.service
connector pair $origin --no-run-hint (service inactive)
connector agents setup
systemctl restart dmw-connector.service
$wait_call"
expect_said "Connected to $origin as new-id."
expect_service active
passed

# Denied, expired (both 1), unreachable (2) and another connector holding the identity (75): the
# service runs again with the pairing it had, nothing is set up and nothing claims a connection.
for code in 1 2 75; do
    run_case "re-pair-not-approved-$code" Linux systemd active "$code" 0 -- --re-pair
    expect_exit 1
    expect_calls "systemctl stop dmw-connector.service
connector pair $origin --no-run-hint (service inactive)
systemctl start dmw-connector.service"
    expect_said "This PC keeps the pairing it had."
    expect_said "The connector runs again with the pairing this PC had."
    expect_not_said "Connected to"
    expect_not_said "Done."
    expect_service active
    passed
done

run_case re-pair-not-approved-service-was-stopped Linux systemd inactive 1 0 -- --re-pair
expect_exit 1
expect_calls "connector pair $origin --no-run-hint (service inactive)"
expect_service inactive
passed

run_case re-pair-interrupted Linux systemd active interrupt 0 -- --re-pair
expect_exit 130
expect_calls "systemctl stop dmw-connector.service
connector pair $origin --no-run-hint (service inactive)
systemctl start dmw-connector.service"
expect_service active
passed

# Ctrl+C while the stop itself waits (Sol r1 S1): systemd still stops it, and it runs again.
run_case re-pair-interrupted-while-stopping Linux systemd active 0 0 interrupt-stop -- --re-pair
expect_exit 130
expect_calls "systemctl stop dmw-connector.service
systemctl start dmw-connector.service"
expect_service active
passed

run_case busy-by-own-service Linux systemd active "75 0" 0
expect_exit 0
expect_calls "connector pair $origin --if-not-paired --no-run-hint (service active)
systemctl stop dmw-connector.service
connector pair $origin --if-not-paired --no-run-hint (service inactive)
connector agents setup
systemctl restart dmw-connector.service
$wait_call"
passed

run_case busy-by-another-connector Linux systemd active "75 75" 0
expect_exit 1
expect_calls "connector pair $origin --if-not-paired --no-run-hint (service active)
systemctl stop dmw-connector.service
connector pair $origin --if-not-paired --no-run-hint (service inactive)
systemctl start dmw-connector.service"
expect_said "This PC isn't paired yet."
expect_service active
passed

run_case refused-after-start Linux systemd active 0 1 healthy
expect_exit 1
expect_said "Not connected to $origin: revoked; pair again."
expect_said "Run the same command again to pair this PC anew."
expect_not_said "Done."
passed

run_case not-connected-in-time Linux systemd active 0 3 healthy
expect_exit 1
expect_said "Not connected within 90 s:"
expect_said "Its log: journalctl --user -u dmw-connector.service"
expect_not_said "Done."
passed

run_case no-service-manager Linux none inactive 0 0
expect_exit 0
expect_calls "connector pair $origin --if-not-paired --no-run-hint (service inactive)
connector agents setup"
expect_said "Start the connector with: dmw-connector run"
expect_not_said "Connected to"
passed

# --- launchd ---

run_case launchd-upgrade Darwin launchd active 0 0 healthy
expect_exit 0
expect_calls "connector pair $origin --if-not-paired --no-run-hint (service active)
connector agents setup
launchctl bootout
launchctl bootstrap
$wait_call"
passed

run_case launchd-re-pair-denied Darwin launchd active 1 0 -- --re-pair
expect_exit 1
expect_calls "launchctl bootout
connector pair $origin --no-run-hint (service inactive)
launchctl bootstrap"
expect_service active
passed

# A refused connector exits 1, which launchd's KeepAlive would start again every minute.
run_case launchd-refused-after-start Darwin launchd active 0 1 healthy
expect_exit 1
expect_calls "connector pair $origin --if-not-paired --no-run-hint (service active)
connector agents setup
launchctl bootout
launchctl bootstrap
$wait_call
launchctl bootout"
expect_service inactive
passed

# --- options ---

run_case re-pair-with-uninstall Linux systemd active 0 0 -- --re-pair --uninstall
expect_exit 1
expect_calls ""
expect_said "choose one"
passed

run_case help-names-re-pair Linux systemd active 0 0 -- --help
expect_exit 0
expect_said "sh -s -- --re-pair"
passed

# --- uninstall (C1-I2, C1-P6) ---
# The service stops first. The connector then erases what this installation keeps (`forget
# --installation`, connector.md "As built: one Windows root and one eraser"); the API keys every
# connector of this user shares stay, and the script's last words say where and how to delete them
# without the program. Only a complete erase removes the program: a partial one (3) shows forget's
# own lines, keeps the program for the next --uninstall and says so.

run_case uninstall-erased Linux systemd active 0 0 installed forget=0 -- --uninstall
expect_exit 0
expect_calls "systemctl disable dmw-connector.service
connector forget --installation --yes (service inactive)"
expect_installed no
expect_said "Removed the DMW Connector."
expect_said "secret-tool clear service dmw-connector"
expect_not_said "forget --all"
passed

run_case uninstall-partly-erased Linux systemd active 0 0 installed forget=3 -- --uninstall
expect_exit 3
expect_calls "systemctl disable dmw-connector.service
connector forget --installation --yes (service inactive)"
expect_installed yes
expect_said "Deleted what it could; some things stay."
expect_said "Run this with --uninstall again"
expect_not_said "Removed the DMW Connector."
passed

run_case launchd-uninstall-partly-erased Darwin launchd active 0 0 installed forget=3 -- --uninstall
expect_exit 3
expect_calls "launchctl bootout
connector forget --installation --yes (service inactive)"
expect_installed yes
expect_said "Run this with --uninstall again"
passed

run_case launchd-uninstall-erased Darwin launchd active 0 0 installed forget=0 -- --uninstall
expect_exit 0
expect_installed no
expect_said "Keychain Access"
expect_not_said "forget --all"
passed

# A connector that runs (2) or a declined question (1): nothing of the connector's goes.
run_case uninstall-refused Linux systemd active 0 0 installed forget=2 -- --uninstall
expect_exit 1
expect_installed yes
expect_said "Stopped: the connector and what it keeps stay"
passed

if [ "$failures" -gt 0 ]; then
    printf '\n%s case(s) failed.\n' "$failures" >&2
    exit 1
fi
printf '\nAll cases passed.\n'
