#!/bin/sh
# dmw-connector-install-script/1
#
# The DMW Connector for Linux and macOS, installed for the person who runs this, from the DMW
# server that served this script (docs/connector-release.md RE-7):
#
#   curl -fsSL https://<DMW server>/connector/install.sh | sh                      install, upgrade
#   curl -fsSL https://<DMW server>/connector/install.sh | sh -s -- --re-pair      pair this PC anew
#   curl -fsSL https://<DMW server>/connector/install.sh | sh -s -- --uninstall    remove it all
#
# It downloads this release's connector for the PC's system and CPU, checks it against the
# release's SHA256SUMS, puts it in ~/.local/share/dmw-connector with `dmw-connector` on PATH
# from ~/.local/bin, starts it at sign-in (a systemd user service, or a launchd LaunchAgent on
# macOS), pairs this PC with the server (`dmw-connector pair`), sets up its agents
# (`dmw-connector agents setup`) and waits until the connector says it is connected. Nothing
# system-wide, no sudo. Run again, it upgrades in place and keeps a pairing that still holds;
# one the server revoked or refused pairs anew. --re-pair replaces the pairing, as for a
# revocation this PC hasn't seen yet or another DMW account; a pairing not approved leaves the
# one it had.
#
# The server writes its address and the release's version into the two lines below as it
# serves the script. Everything else runs in main(), called on the last line, so a download
# cut short runs nothing.

server_origin='@DMW_SERVER_ORIGIN@'
release_version='@DMW_CONNECTOR_VERSION@'

set -u

systemd_unit=dmw-connector.service
launch_agent_label=de.hisqu.dmw.connector.agent
# How long the started connector has to say it is connected: above the 60 s its first start
# takes in the packaged test, agent checks included.
connection_deadline_seconds=90
# `pair`'s answer while a running connector holds this PC's identity (EX_TEMPFAIL).
pair_busy=75
# `forget`'s answer when it deleted only part of what it keeps (connector.md, the eraser's exit codes).
forget_partial=3
# The one line it adds to a shell's startup file where ~/.local/bin isn't on PATH yet; the
# startup file expands it.
# shellcheck disable=SC2016
path_line='export PATH="$HOME/.local/bin:$PATH" # added by the DMW Connector; its --uninstall removes it'

say() {
    printf '%s\n' "$*"
}

fail() {
    printf 'DMW Connector: %s\n' "$*" >&2
    exit 1
}

main() {
    case $server_origin in
        http://* | https://*) ;;
        *) fail "this is the install script as released. Run it from your DMW server: curl -fsSL https://<DMW server>/connector/install.sh | sh" ;;
    esac
    action=install
    re_pair=no
    for argument in "$@"; do
        case $argument in
            --uninstall) action=uninstall ;;
            --re-pair) re_pair=yes ;;
            -h | --help)
                say "Install or upgrade: curl -fsSL $server_origin/connector/install.sh | sh"
                say "Pair this PC anew:  curl -fsSL $server_origin/connector/install.sh | sh -s -- --re-pair"
                say "Remove it all:      curl -fsSL $server_origin/connector/install.sh | sh -s -- --uninstall"
                return 0
                ;;
            *) fail "unknown option $argument (--re-pair, --uninstall or --help)" ;;
        esac
    done
    [ "$action-$re_pair" != uninstall-yes ] || fail "--re-pair pairs this PC anew and --uninstall removes the connector: choose one."
    [ -n "${HOME:-}" ] && [ -d "$HOME" ] || fail "HOME is not set to a folder."
    [ "$(id -u)" != 0 ] || fail "run this as yourself, not as root: the connector is installed for one person, without sudo."
    install_root="$HOME/.local/share/dmw-connector"
    bin_folder="$HOME/.local/bin"
    command_link="$bin_folder/dmw-connector"
    installed_program="$install_root/current/dmw-connector"
    launch_agent="$HOME/Library/LaunchAgents/$launch_agent_label.plist"
    find_platform
    # Commands the connector runs get the terminal where there is one, else nothing: never the
    # rest of a piped script.
    if [ -t 1 ] && (: </dev/tty) 2>/dev/null; then
        terminal=/dev/tty
    else
        terminal=
    fi
    case $action in
        install) install_connector ;;
        uninstall) uninstall_connector ;;
    esac
}

# os, arch and their name, as the release names its packages (write-release-manifest.mjs).
find_platform() {
    case $(uname -s) in
        Linux) os=linux ;;
        Darwin) os=darwin ;;
        *) fail "this script installs on Linux and macOS. On Windows, download the installer on the Connectors page of $server_origin." ;;
    esac
    case $(uname -m) in
        x86_64 | amd64) arch=x86_64 ;;
        aarch64 | arm64) arch=aarch64 ;;
        *) fail "there is no DMW Connector for this CPU ($(uname -m))." ;;
    esac
    # A shell under Rosetta reports an Intel CPU on Apple Silicon.
    if [ "$os" = darwin ] && [ "$arch" = x86_64 ] && [ "$(sysctl -n sysctl.proc_translated 2>/dev/null)" = 1 ]; then
        arch=aarch64
    fi
    if [ "$os" = linux ]; then
        require_glibc
    fi
    platform="$os-$arch"
}

# The connector carries Node 24, which needs glibc 2.28 or newer; musl systems such as Alpine have none.
require_glibc() {
    glibc=$(getconf GNU_LIBC_VERSION 2>/dev/null) || glibc=
    case $glibc in
        "glibc "*) ;;
        *) fail "the DMW Connector needs a Linux with glibc 2.28 or newer; this one has none (musl, as on Alpine?)." ;;
    esac
    glibc=${glibc#glibc }
    glibc_major=${glibc%%.*}
    glibc_minor=${glibc#*.}
    glibc_minor=${glibc_minor%%.*}
    if [ "$glibc_major" -lt 2 ] || { [ "$glibc_major" -eq 2 ] && [ "$glibc_minor" -lt 28 ]; }; then
        fail "the DMW Connector needs glibc 2.28 or newer; this Linux has $glibc."
    fi
}

fetch() {
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL -o "$2" "$1"
    elif command -v wget >/dev/null 2>&1; then
        wget -q -O "$2" "$1"
    else
        fail "this needs curl or wget."
    fi
}

sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | cut -d ' ' -f 1
    elif command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | cut -d ' ' -f 1
    else
        fail "this needs sha256sum or shasum to check the download."
    fi
}

# A connector command with the terminal as its input, or none.
connector() {
    if [ -n "$terminal" ]; then
        "$installed_program" "$@" <"$terminal"
    else
        "$installed_program" "$@" </dev/null
    fi
}

install_connector() {
    files="$server_origin/api/connectors/releases/files/$release_version"
    package="dmw-connector-$release_version-$platform.tar.gz"
    service=none
    service_started=no
    stopped_for_pairing=no
    work=$(mktemp -d "${TMPDIR:-/tmp}/dmw-connector-install.XXXXXX") || fail "couldn't make a temporary folder."
    trap finish_install EXIT
    trap 'exit 130' INT TERM

    say "Downloading DMW Connector $release_version for $platform from $server_origin"
    fetch "$files/SHA256SUMS" "$work/SHA256SUMS" || fail "couldn't download the release's SHA256SUMS from $server_origin."
    expected=$(awk -v name="$package" '$2 == name { print $1 }' "$work/SHA256SUMS")
    if [ -z "$expected" ]; then
        offered=$(sed -n 's/^[0-9a-f]*  dmw-connector-[0-9.]*-\([a-z0-9_]*-[a-z0-9_]*\)\.tar\.gz$/\1/p' "$work/SHA256SUMS" | tr '\n' ' ')
        fail "$server_origin offers no DMW Connector $release_version for $platform${offered:+, only for: $offered}"
    fi
    fetch "$files/$package" "$work/$package" || fail "couldn't download $package."
    [ "$(sha256_of "$work/$package")" = "$expected" ] || fail "$package doesn't match the release's SHA-256. Nothing was installed."
    if ! { mkdir "$work/unpacked" && tar -xzf "$work/$package" -C "$work/unpacked"; }; then
        fail "couldn't unpack $package."
    fi
    [ -f "$work/unpacked/dmw-connector" ] || fail "$package holds no dmw-connector."
    chmod 755 "$work/unpacked/dmw-connector"
    "$work/unpacked/dmw-connector" help >/dev/null 2>&1 </dev/null || fail "the downloaded connector doesn't start on this PC."

    # The new version beside the old one, then `current` points at it: a running connector keeps
    # its own until the service restarts it below.
    mkdir -p "$install_root" "$bin_folder" || fail "couldn't make $install_root or $bin_folder."
    rm -rf "${install_root:?}/$release_version"
    if ! { mkdir "$install_root/$release_version" &&
        mv "$work/unpacked/dmw-connector" "$install_root/$release_version/dmw-connector" &&
        ln -sfn "$release_version" "$install_root/current" &&
        ln -sfn "$installed_program" "$command_link"; }; then
        fail "couldn't install into $install_root."
    fi
    for folder in "$install_root"/*; do
        case ${folder##*/} in
            current | "$release_version") ;;
            *) rm -rf "$folder" ;;
        esac
    done
    say "Installed DMW Connector $release_version in $install_root"
    put_on_path

    register_service
    say ""
    say "Pairing this PC with $server_origin"
    if [ "$re_pair" = yes ]; then
        # A replacement pairing always takes this PC's identity: its own connector stops first.
        stop_service_for_pairing
        pair_this_pc
    else
        # A pairing that still holds stays as it is; a revoked or refused one pairs anew.
        pair_this_pc --if-not-paired
    fi || {
        say ""
        if [ "$re_pair" = yes ]; then
            say "This PC keeps the pairing it had. Run the same command again to pair it anew."
        else
            say "This PC isn't paired yet. Run the same command again to pair it."
        fi
        exit 1
    }
    # Paired: the start below runs the connector with this pairing, so nothing is put back on exit.
    stopped_for_pairing=no
    say ""
    connector agents setup || say "The agent programs weren't set up. Choose them on this PC's page in DMW."
    start_service
    confirm_connection
}

# On every exit: the download goes, and a connector stopped for a pairing that didn't come
# runs again with the pairing it had.
finish_install() {
    rm -rf "$work"
    [ "$stopped_for_pairing" = yes ] || return 0
    stopped_for_pairing=no
    case $service in
        systemd) systemctl --user start "$systemd_unit" ;;
        launchd) launchctl bootstrap "gui/$(id -u)" "$launch_agent" ;;
    esac && say "The connector runs again with the pairing this PC had."
}

# `pair` with the given options. When it has to wait for this script's own connector (busy),
# that connector stops and `pair` is asked once more; any other holder is left alone.
pair_this_pc() {
    connector pair "$server_origin" "$@" --no-run-hint
    paired=$?
    if [ "$paired" = "$pair_busy" ] && [ "$stopped_for_pairing" = no ] && service_runs; then
        say "Stopping the connector's service to pair this PC."
        stop_service_for_pairing
        connector pair "$server_origin" "$@" --no-run-hint
        paired=$?
    fi
    return "$paired"
}

# Whether this script's service runs the connector: systemd's unit active, launchd's agent loaded.
service_runs() {
    case $service in
        systemd) systemctl --user is-active --quiet "$systemd_unit" ;;
        launchd) launchctl print "gui/$(id -u)/$launch_agent_label" >/dev/null 2>&1 ;;
        *) return 1 ;;
    esac
}

# Stops this script's own connector, if it runs, so a pairing can replace its identity;
# finish_install starts it again unless a new pairing came.
stop_service_for_pairing() {
    service_runs || return 0
    # Noted before the stop: an interrupt while it waits still has the service started again.
    stopped_for_pairing=yes
    case $service in
        systemd) systemctl --user stop "$systemd_unit" ;;
        launchd) launchctl bootout "gui/$(id -u)/$launch_agent_label" ;;
    esac || fail "couldn't stop the connector's service to pair this PC."
}

# Connected only as the connector says: its hub's handshake with the server, which the running
# connector records (`status --wait-connected`). A service that runs is not a connection.
confirm_connection() {
    [ "$service_started" = yes ] || return 0
    say ""
    # This script's server, by name: with several configured, the active one may be another.
    connector status --wait-connected "$connection_deadline_seconds" --server "$server_origin"
    case $? in
        0)
            say ""
            say "Done. Sign in to Claude Code or Codex on the Connectors page of $server_origin."
            ;;
        1)
            # The server revoked or refused this PC; the connector stopped and the next run pairs anew.
            # launchd would start it again every minute: unloaded until then.
            [ "$service" != launchd ] || launchctl bootout "gui/$(id -u)/$launch_agent_label" 2>/dev/null
            say "Run the same command again to pair this PC anew."
            exit 1
            ;;
        *)
            say "Its log: $(service_log)"
            exit 1
            ;;
    esac
}

service_log() {
    case $service in
        systemd) printf 'journalctl --user -u %s' "$systemd_unit" ;;
        launchd) printf '%s' "$HOME/Library/Logs/DMW/connector.log" ;;
    esac
}

# ~/.local/bin on PATH for new shells, as command-line tools' installers do; nothing if it is there.
put_on_path() {
    case ":${PATH:-}:" in
        *":$bin_folder:"*) return 0 ;;
    esac
    login_shell=${SHELL:-}
    for startup_file in "$HOME/.profile" "$HOME/.bashrc" "$HOME/.zshrc"; do
        case $startup_file in
            "$HOME/.bashrc") [ -f "$startup_file" ] || continue ;;
            "$HOME/.zshrc") [ -f "$startup_file" ] || [ "${login_shell##*/}" = zsh ] || continue ;;
        esac
        grep -qxF "$path_line" "$startup_file" 2>/dev/null || printf '\n%s\n' "$path_line" >>"$startup_file"
    done
    say "Added $bin_folder to PATH for new terminals. In this one: export PATH=\"\$HOME/.local/bin:\$PATH\""
}

remove_from_path() {
    for startup_file in "$HOME/.profile" "$HOME/.bashrc" "$HOME/.zshrc"; do
        if [ -f "$startup_file" ] && grep -qxF "$path_line" "$startup_file"; then
            # grep -v answers 1 when no line is left, which is still the file to keep.
            grep -vxF "$path_line" "$startup_file" >"$startup_file.dmw-connector"
            [ $? -le 1 ] && cat "$startup_file.dmw-connector" >"$startup_file"
            rm -f "$startup_file.dmw-connector"
        fi
    done
}

# The service that starts the connector at sign-in, written now and started once the PC is paired.
register_service() {
    service=none
    if [ "$os" = darwin ]; then
        case $HOME in
            *[\&\<\>]*) say "Not started at sign-in: the home folder's name can't go into a LaunchAgent."; return 0 ;;
        esac
        mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs/DMW" || return 0
        cat >"$launch_agent" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$launch_agent_label</string>
    <key>ProgramArguments</key>
    <array>
        <string>$command_link</string>
        <string>run</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <dict>
        <key>SuccessfulExit</key>
        <false/>
    </dict>
    <key>ThrottleInterval</key>
    <integer>60</integer>
    <key>StandardOutPath</key>
    <string>$HOME/Library/Logs/DMW/connector.log</string>
    <key>StandardErrorPath</key>
    <string>$HOME/Library/Logs/DMW/connector.log</string>
</dict>
</plist>
EOF
        service=launchd
    elif command -v systemctl >/dev/null 2>&1 && systemctl --user show-environment >/dev/null 2>&1; then
        unit_folder="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
        mkdir -p "$unit_folder" || return 0
        cat >"$unit_folder/$systemd_unit" <<'EOF'
[Unit]
Description=DMW Connector: runs DMW turns on this PC with your agents
Documentation=https://github.com/HisQu/datamodel-workflow

[Service]
ExecStart=%h/.local/bin/dmw-connector run
Restart=on-failure
RestartSec=10
# 1 and 2: revoked, refused or not paired; starting again changes nothing (dmw-connector pair).
RestartPreventExitStatus=1 2

[Install]
WantedBy=default.target
EOF
        systemctl --user daemon-reload && systemctl --user enable --quiet "$systemd_unit" && service=systemd
    else
        say "No systemd user session here, so the connector doesn't start at sign-in. Start it with: dmw-connector run"
    fi
}

# Starts the connector, or restarts it with the new program; whether it connects is
# confirm_connection's to say, not the service's.
start_service() {
    case $service in
        systemd)
            systemctl --user restart "$systemd_unit" || fail "the connector's service didn't start: journalctl --user -u $systemd_unit"
            service_started=yes
            say "Started the connector's service; it starts at sign-in too (systemctl --user status $systemd_unit)."
            ;;
        launchd)
            launchctl bootout "gui/$(id -u)/$launch_agent_label" 2>/dev/null
            if launchctl bootstrap "gui/$(id -u)" "$launch_agent"; then
                service_started=yes
                say "Started the connector; it starts at sign-in too (log: ~/Library/Logs/DMW/connector.log)."
            else
                say "The connector starts at your next sign-in. Until then: dmw-connector run"
            fi
            ;;
        *) say "Start the connector with: dmw-connector run" ;;
    esac
}

uninstall_connector() {
    if [ "$os" = darwin ]; then
        launchctl bootout "gui/$(id -u)/$launch_agent_label" 2>/dev/null
        rm -f "$launch_agent" "$HOME/Library/Logs/DMW/connector.log"
        rmdir "$HOME/Library/Logs/DMW" 2>/dev/null
    elif command -v systemctl >/dev/null 2>&1; then
        systemctl --user disable --now --quiet "$systemd_unit" 2>/dev/null
        rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/$systemd_unit"
        systemctl --user daemon-reload 2>/dev/null
    fi
    if [ -x "$installed_program" ]; then
        # The connector deletes what this installation keeps (`forget --installation`: its keys,
        # pairings, agents' sign-ins for DMW, configuration and data; connector.md "As built: one
        # Windows root and one eraser"). The API keys every connector of this user shares stay. It
        # asks in a terminal; without one, --uninstall was the answer. What it can't delete yet it
        # lists, and the program that can stays for the next --uninstall (C1-I2).
        if [ -n "$terminal" ]; then
            connector forget --installation
        else
            connector forget --installation --yes
        fi
        erased=$?
        if [ "$erased" = "$forget_partial" ]; then
            say "Partly removed: what the connector lists above stays, and so does the connector, which can still remove it. Run this with --uninstall again once that is sorted out."
            exit "$forget_partial"
        elif [ "$erased" != 0 ]; then
            say "Stopped: the connector and what it keeps stay; only its start at sign-in is gone. Run this with --uninstall again to remove it all, or without to set it up again."
            exit 1
        fi
    fi
    rm -rf "${install_root:?}"
    if [ -L "$command_link" ]; then
        rm -f "$command_link"
    fi
    remove_from_path
    say "Removed the DMW Connector. Revoke this PC on the Connectors page of $server_origin as well."
    if [ "$os" = darwin ]; then
        say "API keys you stored stay in your keychain: every DMW Connector of this user shares them. To delete them too, delete the entries named dmw-connector in Keychain Access."
    else
        say "API keys you stored stay in your keychain: every DMW Connector of this user shares them. To delete them too: secret-tool clear service dmw-connector"
    fi
}

main "$@"
