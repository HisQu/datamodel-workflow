#!/bin/sh
# dmw-connector-install-script/1
#
# The DMW Connector for Linux and macOS, installed for the person who runs this, from the DMW
# server that served this script (docs/connector-release.md RE-7):
#
#   curl -fsSL https://<DMW server>/connector/install.sh | sh                      install, upgrade
#   curl -fsSL https://<DMW server>/connector/install.sh | sh -s -- --uninstall    remove it all
#
# It downloads this release's connector for the PC's system and CPU, checks it against the
# release's SHA256SUMS, puts it in ~/.local/share/dmw-connector with `dmw-connector` on PATH
# from ~/.local/bin, starts it at sign-in (a systemd user service, or a launchd LaunchAgent on
# macOS), connects this PC to the server (`dmw-connector pair`) and sets up its agents
# (`dmw-connector agents setup`). Nothing system-wide, no sudo. Run again, it upgrades in place
# and keeps the pairing.
#
# The server writes its address and the release's version into the two lines below as it
# serves the script. Everything else runs in main(), called on the last line, so a download
# cut short runs nothing.

server_origin='@DMW_SERVER_ORIGIN@'
release_version='@DMW_CONNECTOR_VERSION@'

set -u

systemd_unit=dmw-connector.service
launch_agent_label=de.hisqu.dmw.connector.agent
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
    for argument in "$@"; do
        case $argument in
            --uninstall) action=uninstall ;;
            -h | --help)
                say "Install or upgrade: curl -fsSL $server_origin/connector/install.sh | sh"
                say "Remove it all:      curl -fsSL $server_origin/connector/install.sh | sh -s -- --uninstall"
                return 0
                ;;
            *) fail "unknown option $argument (--uninstall or --help)" ;;
        esac
    done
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
    case $os in
        linux) require_glibc ;;
        darwin) require_macos ;;
    esac
    platform="$os-$arch"
}

# The connector's Mac minimum, as the tray's tauri.conf.json declares it: library tools' wheels
# (faiss-cpu) need macOS 14.
require_macos() {
    macos=$(sw_vers -productVersion 2>/dev/null) || macos=
    macos_major=${macos%%.*}
    case $macos_major in
        '' | *[!0-9]*) fail "the DMW Connector needs macOS 14 or newer; this Mac's version could not be read." ;;
    esac
    if [ "$macos_major" -lt 14 ]; then
        fail "the DMW Connector needs macOS 14 or newer; this Mac has macOS $macos."
    fi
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
    work=$(mktemp -d "${TMPDIR:-/tmp}/dmw-connector-install.XXXXXX") || fail "couldn't make a temporary folder."
    trap 'rm -rf "$work"' EXIT
    trap 'exit 130' INT TERM
    # The newest release the server offers for this system: an older one when the offered
    # release lacks its package. A server without that answer leaves the offered one, which
    # then says below whether it has this system.
    if fetch "$server_origin/api/connectors/releases/packages/$platform" "$work/package.json" 2>/dev/null; then
        for_platform=$(sed -n 's/.*"version" *: *"\([0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\)".*/\1/p' "$work/package.json")
        if [ -n "$for_platform" ]; then
            release_version=$for_platform
        fi
    fi
    files="$server_origin/api/connectors/releases/files/$release_version"
    package="dmw-connector-$release_version-$platform.tar.gz"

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
    pair_this_pc
    say ""
    connector agents setup || say "The agent programs weren't set up. Choose them on this PC's page in DMW."
    if ! start_service; then
        # The server may refuse a pairing only once the connector connects. `run` records that
        # refusal, so pairing once more starts over with a pairing the server accepts (#233).
        pair_this_pc
        start_service || fail "the connector stopped right after it started. It said:
$(journalctl --user -u "$systemd_unit" -n 5 -o cat --no-pager 2>/dev/null)
More: journalctl --user -u $systemd_unit"
    fi
    say ""
    say "Done. Sign in to Claude Code or Codex on the Connectors page of $server_origin."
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
            grep -vxF "$path_line" "$startup_file" >"$startup_file.dmw-connector" &&
                cat "$startup_file.dmw-connector" >"$startup_file"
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

# Pairs this PC unless it holds a pairing the server hasn't ended; stops the script if it isn't paired.
pair_this_pc() {
    say ""
    say "Connecting this PC to $server_origin"
    if ! connector pair "$server_origin" --if-not-paired --no-run-hint; then
        say ""
        say "This PC isn't connected yet. Run the same command again to connect it."
        exit 1
    fi
}

# Fails when the service doesn't start; returns 1 when it stops right after it started.
start_service() {
    case $service in
        systemd)
            systemctl --user restart "$systemd_unit" || fail "the connector's service didn't start: journalctl --user -u $systemd_unit"
            # A connector that can't start stops within moments (no keychain, no pairing, or one the
            # server refuses at its first connect), so it is watched for a while, not looked at once.
            for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
                sleep 1
                systemctl --user is-active --quiet "$systemd_unit" || return 1
            done
            say "The connector runs now and starts at sign-in (systemctl --user status $systemd_unit)."
            ;;
        launchd)
            launchctl bootout "gui/$(id -u)/$launch_agent_label" 2>/dev/null
            if launchctl bootstrap "gui/$(id -u)" "$launch_agent"; then
                say "The connector runs now and starts at sign-in (log: ~/Library/Logs/DMW/connector.log)."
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
        # The connector deletes what it keeps: keys, pairings, configuration and data. It asks
        # in a terminal; without one, --uninstall was the answer. If it keeps them, so does
        # this, with the program that can delete them.
        if [ -n "$terminal" ]; then
            connector forget --all
        else
            connector forget --all --yes
        fi || {
            say "Stopped: the connector and what it keeps stay; only its start at sign-in is gone. Run this with --uninstall again to remove it all, or without to set it up again."
            exit 1
        }
    fi
    rm -rf "${install_root:?}"
    if [ -L "$command_link" ]; then
        rm -f "$command_link"
    fi
    remove_from_path
    say "Removed the DMW Connector. Revoke this PC on the Connectors page of $server_origin as well."
}

main "$@"
