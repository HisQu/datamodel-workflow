#!/bin/sh
# A real-agent walk job's first step (job.py): whether this host's Codex is signed in, before
# anything is set up, so a job on a host without it fails within a minute and says why.
# The fleet owner's check (Harness scratch fleet-owner-20261031/codex-login-check.sh, 31 Oct),
# moved here for the job that needs it: the sign-in file by stat only and `codex login status`'s
# exit code, never the credential. `codex login status` reads only that file and exits 0 on a
# sign-in the service no longer takes (Office-PC, 29 Oct), so one tiny real call follows under a
# deadline; a 401 from it means no sign-in. The call's LLM is discovered, not named here: the
# newest Astra the account lists (`codex debug models`), never a Sol and never one before
# gpt-6.3-astra (the owner's rule of 13 Dec, Lords rule.astra-and-terra). The walks run the
# connector's bundled Codex, not this host's: when the host's CLI lists no such Astra (an older
# CLI asks the provider with its own version), the call is skipped and said so, and the sign-in
# rests on `codex login status`; the walk's first turn shows a refused one. A successful call's
# answer is dropped; a failed call or listing keeps the CLI's own error text, its last lines
# with anything shaped like a key or token cut out, so the record says why. Codex gets a bus
# that leads nowhere, as in the walks (connectors.HOST_CONFIGURATION), so it can only use its
# home's auth.json. Writes $FLEET_OUT/codex-sign-in.txt; exit 0 signed in, 1 not.
set -u
out="$FLEET_OUT/codex-sign-in.txt"
home="${CODEX_HOME:-$HOME/.codex}"
auth="$home/auth.json"
codex="$HOME/.local/bin/codex"
[ -x "$codex" ] || codex=$(command -v codex 2>/dev/null || true)
nobus="unix:path=/nonexistent/no-bus"

absent() {
    echo "verdict: absent: $1" >> "$out"
    cat "$out"
    exit 1
}

# The CLI's own error text from stdin: its last lines, cut to a line's length, with keys,
# tokens, bearer values and long opaque strings replaced, so no credential reaches the record.
error_text() {
    python3 -c '
import re, sys
lines = [line.rstrip() for line in sys.stdin.read().splitlines() if line.strip()][-8:]
secret = re.compile(r"(?i)(bearer\s+\S+|sk-[A-Za-z0-9_-]{8,}|eyJ[A-Za-z0-9_.-]{10,}|[A-Za-z0-9_+/=.-]{32,})")
for line in lines:
    print("  | " + secret.sub("[cut]", line)[:300])
'
}

{
    echo "host: $(hostname) user: $(id -un)"
    if [ -n "$codex" ]; then echo "codex: $codex ($("$codex" --version 2>/dev/null | head -n 1))"; else echo "codex: none"; fi
    if [ -f "$auth" ]; then echo "auth file: present, $(stat -c '%s bytes, mode %a, written %y' "$auth")"; else echo "auth file: absent"; fi
} > "$out" 2>&1
[ -n "$codex" ] || absent "no Codex CLI on this host"
[ -s "$auth" ] || absent "no sign-in file at $auth"
command -v python3 > /dev/null 2>&1 || absent "no python3 on this host to read the model list"
timeout 30 "$codex" login status > /dev/null 2>&1
status=$?
echo "codex login status: exit $status (output discarded)" >> "$out"
[ "$status" -eq 0 ] || absent "codex login status exited $status"

# The LLMs the account offers, as the CLI lists them after refreshing its catalogue.
errors="$FLEET_OUT/.codex-models-errors"
catalogue=$(DBUS_SESSION_BUS_ADDRESS="$nobus" timeout 60 "$codex" debug models < /dev/null 2> "$errors")
listed=$?
if [ "$listed" -ne 0 ]; then
    echo "codex debug models: exit $listed; its error text:" >> "$out"
    error_text < "$errors" >> "$out"
fi
rm -f -- "$errors"
[ "$listed" -eq 0 ] || absent "the CLI could not list the account's models (exit $listed)"
picked=$(printf '%s' "$catalogue" | python3 -c '
import json, re, sys
FLOOR = (6, 3)  # the owner, 13 Dec: never an Astra before gpt-6.3-astra
try:
    models = json.load(sys.stdin).get("models", [])
except ValueError:
    print("offered: (not JSON)"); sys.exit(0)
listed = sorted(m["slug"] for m in models if isinstance(m, dict) and m.get("visibility") == "list" and isinstance(m.get("slug"), str))
print("offered: " + (", ".join(listed) or "none"))
astras = []
for slug in listed:
    found = re.fullmatch(r"gpt-(\d+(?:\.\d+)*)-astra", slug)
    if found:
        version = tuple(int(part) for part in found[1].split("."))
        astras.append((version + (0,) * (2 - len(version)), slug))
newest = max(astras, default=None)
print("picked: " + (newest[1] if newest is not None and newest[0] >= FLOOR else ""))
')
echo "codex debug models: $(printf '%s\n' "$picked" | sed -n 's/^offered: //p')" >> "$out"
model=$(printf '%s\n' "$picked" | sed -n 's/^picked: //p')
if [ -z "$model" ]; then
    echo "codex exec: skipped: this host's Codex lists no Astra at gpt-6.3-astra or newer; the walk's bundled Codex lists its own" >> "$out"
    echo "verdict: present (login status only)" >> "$out"
    cat "$out"
    exit 0
fi

# The tiny real call: a successful answer is dropped; a failed one keeps its error text.
answer=$(DBUS_SESSION_BUS_ADDRESS="$nobus" timeout 120 "$codex" exec \
    --skip-git-repo-check --sandbox read-only -m "$model" "Reply with the single word OK." \
    < /dev/null 2>&1)
called=$?
refused=no
if [ "$called" -ne 0 ]; then
    case $answer in
        *401* | *[Uu]nauthorized*) refused=yes ;;
    esac
fi
echo "codex exec -m $model: exit $called, refused: $refused" >> "$out"
if [ "$called" -ne 0 ]; then
    echo "its error text:" >> "$out"
    printf '%s\n' "$answer" | error_text >> "$out"
fi
answer=
[ "$refused" = no ] || absent "the service refused the sign-in (401): it needs signing in again"
[ "$called" -eq 0 ] || absent "the real call on $model failed (exit $called)"
echo "verdict: present" >> "$out"
cat "$out"
