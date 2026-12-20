#!/bin/sh
# DMW's gate toolchain on a fleet host: install, prune, describe (README.md beside this file).
#
#   install-toolchain.sh [--dry-run] [install|prune|env|status]
#
# install  download each [[tool]] of the repository's versions.toml, check its sha256, unpack it
#          and link it into bin/; then let uv install the manifest's Python. Idempotent.
# prune    remove what the manifest no longer names, then shrink uv's and npm's caches
#          until the folder is near cache_limit_mb.
# env      print the toolchain `export` lines; inside a fleet job, create its temporary folder.
# status   print the tools' versions, the Python uv finds and the folder's size (changes nothing).
# --dry-run  print what install or prune would do, with every path, URL and checksum.
#
# Writes stay below ~/fleet/cache/dmw-gate/ (guarded), except the fleet job's tmp folder.
set -eu

usage() {
    echo "usage: $0 [--dry-run] [install|prune|env|status]" >&2
    exit 2
}

dry_run=false
command=install
for argument in "$@"; do
    case $argument in
        --dry-run) dry_run=true ;;
        install | prune | env | status) command=$argument ;;
        *) usage ;;
    esac
done

note() { printf 'dmw-gate: %s\n' "$*"; }
fail() {
    printf 'dmw-gate: error: %s\n' "$*" >&2
    exit 1
}

case ${HOME:-} in
    /?*) ;;
    *) fail "HOME must be an absolute path" ;;
esac
cache_parent=$HOME/fleet/cache
root=$cache_parent/dmw-gate
case $root in
    *[!A-Za-z0-9/._-]*) fail "unsupported characters in $root" ;;
esac
manifest=$(cd -P "$(dirname "$0")/../.." && pwd)/versions.toml
# `prune` shrinks the cache (tools, Python, uv and npm caches) towards this size.
cache_limit_mb=1024

# Every path this script writes passes here: strictly below $root, without . or .. parts.
guard() {
    case $1 in
        "$root"/?*) ;;
        *) fail "refusing to write outside $root: $1" ;;
    esac
    case /$1/ in
        */../* | */./*) fail "refusing a path with . or .. in it: $1" ;;
    esac
}

remove() {
    guard "$1"
    if $dry_run; then
        note "would remove $1"
    else
        rm -rf "$1"
        note "removed $1"
    fi
}

# --- manifest --------------------------------------------------------------------------------
# Prints "setting<TAB>key<TAB>value" and "tool<TAB>name<TAB>version<TAB>url<TAB>sha256<TAB>source<TAB>bins".
read_manifest() {
    awk '
        function fail(message) {
            printf "dmw-gate: error: %s:%d: %s\n", FILENAME, NR, message > "/dev/stderr"
            failed = 1
            exit 1
        }
        function safe_relative(path) {
            return path ~ /^[A-Za-z0-9_][A-Za-z0-9._\/-]*$/ && path !~ /(^|\/)\.\.?(\/|$)/
        }
        function flush(   i, count, parts, base) {
            if (!in_tool) return
            for (i = 1; i <= 6; i++) if (!(keys[i] in tool)) fail("[[tool]] misses " keys[i])
            if (tool["name"] !~ /^[a-z][a-z0-9-]*$/) fail("bad name " tool["name"])
            if (tool["version"] !~ /^[0-9][0-9A-Za-z.+-]*$/) fail("bad version " tool["version"])
            if (tool["url"] !~ /^https:\/\/[A-Za-z0-9.\/_+-]+\/[A-Za-z0-9._+-]+\.tar\.gz$/) fail("bad url " tool["url"])
            if (length(tool["sha256"]) != 64 || tool["sha256"] ~ /[^0-9a-f]/) fail("bad sha256 " tool["sha256"])
            if (tool["checksum_source"] !~ /^https:\/\//) fail("checksum_source must be an https URL")
            count = split(tool["bin"], parts, " ")
            if (count == 0) fail("bin is empty")
            for (i = 1; i <= count; i++) {
                if (!safe_relative(parts[i])) fail("bad bin path " parts[i])
                base = parts[i]; sub(/.*\//, "", base)
                if (base in linked) fail("two tools link bin/" base)
                linked[base] = 1
            }
            printf "tool\t%s\t%s\t%s\t%s\t%s\t%s\n", tool["name"], tool["version"], tool["url"], tool["sha256"], tool["checksum_source"], tool["bin"]
            split("", tool)
        }
        BEGIN { split("name version url sha256 checksum_source bin", keys, " ") }
        /^[ \t]*(#.*)?$/ { next }
        /^\[\[tool\]\][ \t]*$/ { flush(); in_tool = 1; skip = 0; next }
        # Images, CI actions, npm tools, connector downloads, the model fetch and images built here are pinned here but installed elsewhere.
        /^\[\[(image|action|npm_tool|connector_tool|model_fetch|built_image)\]\][ \t]*$/ { flush(); in_tool = 0; skip = 1; next }
        skip { next }
        {
            if (!match($0, /^[a-z_0-9]+[ \t]*=[ \t]*/)) fail("unreadable line")
            key = $0; sub(/[ \t]*=.*$/, "", key)
            value = substr($0, RLENGTH + 1); sub(/[ \t]+$/, "", value)
            if (value ~ /^"[^"\\\t]*"$/) value = substr(value, 2, length(value) - 2)
            else if (value ~ /^\[[ \t]*"[^"\\\t ]*"([ \t]*,[ \t]*"[^"\\\t ]*")*[ \t]*\]$/) {
                gsub(/^\[[ \t]*"|"[ \t]*\]$/, "", value); gsub(/"[ \t]*,[ \t]*"/, " ", value)
            } else if (value !~ /^[0-9]+$/) fail("unsupported value for " key)
            if (in_tool) {
                known = 0
                for (i = 1; i <= 6; i++) if (keys[i] == key) known = 1
                if (!known) fail("unknown tool key " key)
                if (key in tool) fail("duplicate key " key)
                tool[key] = value
            } else if (key == "python" && value ~ /^3\.[0-9]+$/) printf "setting\t%s\t%s\n", key, value
            else fail("unknown or malformed setting " key)
        }
        END { if (!failed) flush() }
    ' "$manifest"
}

[ -f "$manifest" ] || fail "manifest missing: $manifest"
records=$(read_manifest) || fail "the manifest is invalid"
setting() { printf '%s\n' "$records" | awk -F '\t' -v key="$1" '$1 == "setting" && $2 == key { print $3 }'; }
python_version=$(setting python)
[ -n "$python_version" ] || fail "the manifest sets no python"
tab=$(printf '\t')
tools=$(printf '%s\n' "$records" | grep "^tool$tab" || true)
[ -n "$tools" ] || fail "the manifest names no [[tool]]"

# --- environment -----------------------------------------------------------------------------
# The one place that says where a DMW job's tools and caches live. Nothing goes to ~/.cache,
# ~/.local or a shell profile; uv uses only its own Python, never one found on the host's PATH.
env_lines() {
    cat << EOF
export PATH='$root/bin':"\$PATH"
export UV_CACHE_DIR='$root/uv-cache'
export UV_PYTHON_INSTALL_DIR='$root/python'
export UV_PYTHON_BIN_DIR='$root/python-bin'
export UV_PYTHON_INSTALL_BIN=0
export UV_PYTHON_PREFERENCE=only-managed
export UV_TOOL_DIR='$root/uv-tools'
export UV_TOOL_BIN_DIR='$root/uv-tools-bin'
export npm_config_cache='$root/npm-cache'
export npm_config_update_notifier=false
export XDG_CACHE_HOME='$root/xdg-cache'
export XDG_DATA_HOME='$root/xdg-data'
EOF
    if [ -n "${FLEET_OUT:-}" ]; then
        mkdir -p "$(dirname "$FLEET_OUT")/tmp"
        printf "export TMPDIR='%s/tmp'\n" "$(dirname "$FLEET_OUT")"
    fi
}

size_mb() { du -sk "$root" 2> /dev/null | awk '{ printf "%d", $1 / 1024 }'; }

# --- install ---------------------------------------------------------------------------------
cleanup_path=
cleanup() { [ -z "$cleanup_path" ] || rm -rf "$cleanup_path"; }
trap cleanup EXIT
trap 'exit 130' INT TERM

# One install or prune at a time per host. The kernel releases the lock when the process ends.
prepare_root() {
    [ -d "$cache_parent" ] || fail "$cache_parent is missing; this script only adds to a fleet host's cache"
    [ ! -L "$root" ] || fail "$root is a symbolic link; refusing"
    command -v flock > /dev/null 2>&1 || fail "flock (util-linux) is not installed"
    if ! $dry_run; then
        mkdir -p "$root/bin" "$root/tools" "$root/downloads"
        exec 9> "$root/.lock"
        flock -w 900 9 || fail "another install or prune held $root/.lock for 15 minutes"
    fi
}

check_prerequisites() {
    for program in tar gzip; do
        command -v "$program" > /dev/null 2>&1 || fail "$program is not installed"
    done
    command -v curl > /dev/null 2>&1 || command -v wget > /dev/null 2>&1 || fail "neither curl nor wget is installed"
    command -v sha256sum > /dev/null 2>&1 || command -v shasum > /dev/null 2>&1 || fail "neither sha256sum nor shasum is installed"
}

download() {
    guard "$2"
    if command -v curl > /dev/null 2>&1; then
        curl -fsSL --proto '=https' --tlsv1.2 --retry 3 -o "$2" "$1"
    else
        wget -q -O "$2" "$1"
    fi
}

sha256_of() {
    if command -v sha256sum > /dev/null 2>&1; then
        sha256sum "$1" | cut -d ' ' -f 1
    else
        shasum -a 256 "$1" | cut -d ' ' -f 1
    fi
}

install_tool() { # name version url sha256 checksum_source bins
    tool_dir=$root/tools/$1-$2
    part=$root/downloads/${3##*/}.part
    guard "$tool_dir"
    if [ "$(cat "$tool_dir/.dmw-sha256" 2> /dev/null || true)" = "$4" ]; then
        note "$1 $2: already in $tool_dir"
    elif $dry_run; then
        note "$1 $2: would download $3"
        note "    to $part, check sha256 $4 (from $5),"
        note "    unpack into $tool_dir"
    else
        note "$1 $2: downloading $3"
        cleanup_path=$part
        download "$3" "$part"
        actual=$(sha256_of "$part")
        [ "$actual" = "$4" ] || fail "$1: the download's sha256 is $actual, the manifest expects $4 (from $5)"
        staging=$root/tools/.staging-$1-$2-$$
        guard "$staging"
        rm -rf "$staging"
        mkdir "$staging"
        cleanup_path=$staging
        tar -xzf "$part" -C "$staging"
        rm -f "$part"
        printf '%s\n' "$4" > "$staging/.dmw-sha256"
        rm -rf "$tool_dir"
        mv "$staging" "$tool_dir"
        cleanup_path=
        note "$1 $2: sha256 checked, unpacked into $tool_dir"
    fi
    for relative in $6; do
        link=$root/bin/${relative##*/}
        guard "$link"
        if $dry_run; then
            note "    would link $link -> $tool_dir/$relative"
            continue
        fi
        [ -e "$tool_dir/$relative" ] || fail "$1: $tool_dir/$relative is not in the archive"
        rm -f "$link"
        ln -s "$tool_dir/$relative" "$link"
    done
}

install_python() {
    for name in python python3; do guard "$root/bin/$name"; done
    if $dry_run; then
        note "python $python_version: would run 'uv python install $python_version' into $root/python"
        note "    and link $root/bin/python and $root/bin/python3 to the Python it finds"
        return
    fi
    eval "$(env_lines)"
    uv python install "$python_version"
    interpreter=$(uv python find "$python_version")
    case $interpreter in
        "$root"/python/*) ;;
        *) fail "uv found $interpreter, outside $root/python" ;;
    esac
    for name in python python3; do
        rm -f "$root/bin/$name"
        ln -s "$interpreter" "$root/bin/$name"
    done
    note "python $python_version: $interpreter"
}

install() {
    prepare_root
    check_prerequisites
    if $dry_run; then
        note "dry run on $(hostname): nothing is changed"
        note "root $root ($([ -d "$root" ] && echo "exists, $(size_mb) MB" || echo "would be created"))"
        note "manifest $manifest"
    fi
    while IFS=$tab read -r _ name version url sha256 source bins; do
        install_tool "$name" "$version" "$url" "$sha256" "$source" "$bins"
    done << EOF
$tools
EOF
    install_python
    if $dry_run; then
        note "a job then evaluates these lines (install-toolchain.sh env):"
        env_lines
    else
        note "installed; the folder holds $(size_mb) MB"
    fi
}

# --- prune -----------------------------------------------------------------------------------
prune_step() { # description command...
    size=$(size_mb)
    [ "$size" -gt "$cache_limit_mb" ] || return 0
    description=$1
    shift
    if $dry_run; then
        note "${size} MB > ${cache_limit_mb} MB: would run $description"
        return 0
    fi
    note "${size} MB > ${cache_limit_mb} MB: $description"
    "$@"
}

prune() {
    if [ ! -d "$root" ]; then
        note "$root does not exist; nothing to prune"
        return 0
    fi
    prepare_root
    wanted=" "
    while IFS=$tab read -r _ name version _; do
        wanted="$wanted$name-$version "
    done << EOF
$tools
EOF
    for entry in "$root"/tools/* "$root"/tools/.staging-* "$root"/downloads/*; do
        [ -e "$entry" ] || continue
        case $wanted in *" ${entry##*/} "*) continue ;; esac
        remove "$entry"
    done
    for link in "$root"/bin/*; do
        if [ -L "$link" ] && [ ! -e "$link" ]; then remove "$link"; fi
    done
    eval "$(env_lines)"
    if command -v uv > /dev/null 2>&1; then prune_step "uv cache prune" uv cache prune; fi
    if command -v npm > /dev/null 2>&1; then prune_step "npm cache clean" npm cache clean --force; fi
    if command -v uv > /dev/null 2>&1; then prune_step "uv cache clean" uv cache clean; fi
    if [ -d "$root/xdg-cache" ]; then prune_step "remove $root/xdg-cache" remove "$root/xdg-cache"; fi
    size=$(size_mb)
    if [ "$size" -gt "$cache_limit_mb" ]; then
        note "still ${size} MB: the tools and Python alone exceed ${cache_limit_mb} MB"
    else
        note "${size} MB of ${cache_limit_mb} MB"
    fi
}

# --- status ----------------------------------------------------------------------------------
status() {
    eval "$(env_lines)"
    note "host $(hostname), root $root"
    for tool in uv node npm just; do
        where=$(command -v "$tool" || echo missing)
        case $where in
            "$root"/bin/*) note "$tool $("$tool" --version 2>&1 | head -n 1) ($where)" ;;
            *) note "$tool: not from the toolchain ($where)" ;;
        esac
    done
    note "uv python find $python_version: $(uv python find "$python_version" 2>&1 || true)"
    note "python3 on the job's PATH: $(command -v python3 || echo missing)"
    [ ! -d "$root" ] || note "the folder holds $(size_mb) MB (limit ${cache_limit_mb} MB)"
}

case $command in
    install) install ;;
    prune) prune ;;
    env) env_lines ;;
    status) status ;;
esac
