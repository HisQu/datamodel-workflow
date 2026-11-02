#!/bin/sh
# A walk job's own keychain for its connectors on a Linux host (keychain.py): a private D-Bus
# session and a GNOME Keyring unlocked with a password made for the job, all under the folder
# given, so nothing reaches the account's own session or keyring. The keyring is the job's own:
# its packages are downloaded and unpacked into the folder, never installed, and run only on the
# job's bus, never D-Bus activated, so no prompt can open anywhere (the fleet, 2 Nov 2026). It
# prints READY once the Secret Service answers, then waits; its Service stops the whole group.
# The pattern of connector/packaging/unix/test-install-linux.sh, in one process group.
#   keychain.sh <folder>      (KEYCHAIN_PASSWORD in the environment, never an argument;
#                              KEYCHAIN_SOCKETS: a short private folder for the sockets, whose
#                              paths may not pass 108 bytes; keychain.py makes and removes it)
set -eu
folder=$1
sockets=$KEYCHAIN_SOCKETS
provider="$folder/provider"
mkdir -p "$folder/data" "$provider/packages" "$provider/root"
chmod 700 "$sockets"
# The daemon and the two libraries it loads that a host may lack; its Depends otherwise name
# prompts, viewers and session setup, which a job never uses.
(cd "$provider/packages" && apt-get download gnome-keyring libgck-1-0 libgcr-base-3-1)
for package in "$provider"/packages/*.deb; do
    dpkg-deb --field "$package" Package Version | tr '\n' ' '
    echo
    dpkg-deb -x "$package" "$provider/root"
done
libraries=$(dirname "$(find "$provider/root" -name 'libgck-1.so.0' | head -n 1)")
export DBUS_SESSION_BUS_ADDRESS="unix:path=$sockets/bus"
export XDG_RUNTIME_DIR="$sockets" XDG_DATA_HOME="$folder/data"
dbus-daemon --session --nofork --nopidfile --address="$DBUS_SESSION_BUS_ADDRESS" &
tries=0
until [ -S "$sockets/bus" ]; do
    tries=$((tries + 1))
    [ "$tries" -le 100 ] || { echo "no session bus at $sockets/bus" >&2; exit 1; }
    sleep 0.1
done
printf '%s' "$KEYCHAIN_PASSWORD" | LD_LIBRARY_PATH="$libraries" \
    "$provider/root/usr/bin/gnome-keyring-daemon" --foreground --unlock --components=secrets &
tries=0
until busctl --user status org.freedesktop.secrets >/dev/null 2>&1; do
    tries=$((tries + 1))
    [ "$tries" -le 100 ] || { echo "no Secret Service on the job's bus" >&2; exit 1; }
    sleep 0.2
done
echo READY
wait
