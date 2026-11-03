#!/usr/bin/env bash
# The release job's update signing, end to end, with a throwaway key (O-5): generate a key in a
# temporary folder, sign a stand-in installer with Tauri's signer, write the release manifests,
# and check the signature as the updater does (updates.rs). The folder and key are deleted on
# every exit path. The real key is never made here: it stays on the PC that signs releases
# (updater-key.mjs).
set -euo pipefail
tray="$(cd "$(dirname "$0")/.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
version="0.1.0"
cd "$tray"
npx tauri signer generate --ci --password "" --write-keys "$scratch/key" > /dev/null
installer="$scratch/dmw-connector-$version-windows-x86_64-setup.exe"
head -c 65536 /dev/urandom > "$installer"
TAURI_SIGNING_PRIVATE_KEY_PASSWORD="" npx tauri signer sign --private-key-path "$scratch/key" --password "" --app-version "$version" "$installer" > /dev/null
node scripts/write-release-manifest.mjs --public-key-file "$scratch/key.pub" "$scratch" "$version" "Signing test"
cd src-tauri
DMW_TEST_SIGNING_FOLDER="$scratch" DMW_TEST_SIGNED_VERSION="$version" cargo test --quiet -- --ignored --nocapture a_release_signature
