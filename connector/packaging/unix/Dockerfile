# The packaged install test's images (test-install-linux.sh). Build context: a tar of the
# files the stages copy, from the committed tree, so Docker's cache reuses a stage until they
# or this file change.

# The release builder: the gate's toolchain at the pinned versions, then `just` builds the
# release from the checkout the test streams in.
# pinned in versions.toml: image "ubuntu"
FROM ubuntu@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852 AS builder
RUN apt-get update -qq \
    && DEBIAN_FRONTEND=noninteractive apt-get install -qq --yes --no-install-recommends \
       curl ca-certificates xz-utils git \
    && rm -rf /var/lib/apt/lists/*
COPY versions.toml /toolchain/versions.toml
COPY scripts/fleet/install-toolchain.sh /toolchain/scripts/fleet/install-toolchain.sh
RUN mkdir -p /root/fleet/cache && sh /toolchain/scripts/fleet/install-toolchain.sh install

# ada's PC: Ubuntu with systemd, a session bus and GNOME Keyring.
# pinned in versions.toml: image "ubuntu"
FROM ubuntu@sha256:fe81560990fae86dc4743202b2cb4d3df98d0bcf949173cecef15ce1127ef852 AS client
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
       systemd systemd-sysv dbus dbus-user-session gnome-keyring libsecret-tools curl ca-certificates procps \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 1001 --shell /bin/bash ada
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
