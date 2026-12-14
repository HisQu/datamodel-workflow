#!/bin/sh
# A real-agent walk job's first step (job.py): whether this host's Codex is signed in, before
# anything is set up, so a job on a host without it fails within a minute and says why.
# The fleet owner's check (Harness scratch fleet-owner-20261031/codex-login-check.sh, 31 Oct),
# moved here for the job that needs it: the sign-in file by stat only and `codex login status`'s
# exit code, never the credential. `codex login status` reads only that file and exits 0 on a
# sign-in the service no longer takes (Office-PC, 29 Oct), so one tiny real call follows under a
# deadline; a 401 from it means no sign-in. Codex's output is never printed. Codex gets a bus
# that leads nowhere, as in the walks (connectors.HOST_CONFIGURATION), so it can only use its
# home's auth.json. Writes $FLEET_OUT/codex-sign-in.txt; exit 0 signed in, 1 not.
set -u
out="$FLEET_OUT/codex-sign-in.txt"
home="${CODEX_HOME:-$HOME/.codex}"
auth="$home/auth.json"
codex="$HOME/.local/bin/codex"
[ -x "$codex" ] || codex=$(command -v codex 2>/dev/null || true)

absent() {
    echo "verdict: absent: $1" >> "$out"
    cat "$out"
    exit 1
}

{
    echo "host: $(hostname) user: $(id -un)"
    if [ -n "$codex" ]; then echo "codex: $codex ($("$codex" --version 2>/dev/null | head -n 1))"; else echo "codex: none"; fi
    if [ -f "$auth" ]; then echo "auth file: present, $(stat -c '%s bytes, mode %a, written %y' "$auth")"; else echo "auth file: absent"; fi
} > "$out" 2>&1
[ -n "$codex" ] || absent "no Codex CLI on this host"
[ -s "$auth" ] || absent "no sign-in file at $auth"
timeout 30 "$codex" login status > /dev/null 2>&1
status=$?
echo "codex login status: exit $status (output discarded)" >> "$out"
[ "$status" -eq 0 ] || absent "codex login status exited $status"
# The tiny real call: its answer is kept in this variable only, then dropped. Its exit code
# decides; a failed call's answer only names the reason (a refused sign-in fails the call).
answer=$(DBUS_SESSION_BUS_ADDRESS="unix:path=/nonexistent/no-bus" timeout 120 "$codex" exec \
    --skip-git-repo-check --sandbox read-only -m gpt-6.3-astra "Reply with the single word OK." \
    < /dev/null 2>&1)
called=$?
refused=no
if [ "$called" -ne 0 ]; then
    case $answer in
        *401* | *[Uu]nauthorized*) refused=yes ;;
    esac
fi
answer=
echo "codex exec: exit $called, refused: $refused (output discarded)" >> "$out"
[ "$refused" = no ] || absent "the service refused the sign-in (401): it needs signing in again"
[ "$called" -eq 0 ] || absent "the real call failed (exit $called)"
echo "verdict: present" >> "$out"
cat "$out"
