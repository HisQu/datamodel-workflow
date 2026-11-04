// Writes a connector release's manifests (O-5, plan CI-9) from the signed installers in one
// folder. The release job runs it once all systems are built; the DMW server serves the folder
// as its release channel (`/connectors/releases/…`).
//
// Usage: node write-release-manifest.mjs <release folder> <version> [<notes>]
// The folder holds each system's installer and its `.sig`, named as the release job names them:
//   dmw-connector-<version>-windows-x86_64-setup.exe(.sig)
//   dmw-connector-<version>-darwin-aarch64.app.tar.gz(.sig)   (the updater's macOS archive)
//   dmw-connector-<version>-darwin-aarch64.dmg                 (first download only, no .sig)
//   dmw-connector-<version>-linux-x86_64.tar.gz                (a package the install script
//   dmw-connector-<version>-darwin-aarch64.tar.gz               installs, no .sig; RE-7)
//   dmw-connector-<version>-install.sh                         (that script)
// It writes:
// - latest.json: Tauri's updater manifest. Each platform's `url` is the file's name; the server
//   serves it with its own address in front, so the same folder works on any server;
// - downloads.json: what the web app offers, per system: an installer to download, or a package
//   the install script installs (`kind`);
// - SHA256SUMS: every file's hash, shown beside the download (trust on first use, CI-9), and
//   the install script's check of its package.
// With --unsigned (a release not signed yet, docs/connector-release.md RE-6), the installers are
// offered for download only: no latest.json, so no tray is offered an update.
//
// Every signature is checked before latest.json names it (release-signatures.mjs): made by the
// key the tray trusts (tauri.conf.json's `plugins.updater.pubkey`, or --public-key-file for a
// test identity's own key), over the file, for this version. Otherwise nothing is written.
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";

import { ReleaseSignatureError, trustedPublicKey, verifyReleaseSignature } from "./release-signatures.mjs";

const { values: options, positionals } = parseArgs({
  allowPositionals: true,
  options: { unsigned: { type: "boolean", default: false }, "public-key-file": { type: "string" } },
});
const unsigned = options.unsigned;
const [folder, version, notes = ""] = positionals;
if (folder === undefined || version === undefined || !/^\d+\.\d+\.\d+$/.test(version)) {
  throw new Error("Usage: node write-release-manifest.mjs [--unsigned] [--public-key-file <file>] <release folder> <major.minor.patch version> [<notes>]");
}
const publicKey = unsigned ? null : options["public-key-file"] === undefined ? trustedPublicKey() : fs.readFileSync(options["public-key-file"], "utf8").trim();
const prefix = `dmw-connector-${version}-`;
const files = fs.readdirSync(folder).filter((name) => name.startsWith(prefix) && !name.endsWith(".sig")).sort();
if (files.length === 0) throw new Error(`No dmw-connector-${version}-* files in ${folder}.`);

/** What a file is for: the tray's update, a download (`installer` or `package`), both, or neither. */
const purposes = {
  "-setup.exe": { update: true, download: "installer" },
  ".app.tar.gz": { update: true, download: null },
  ".dmg": { update: false, download: "installer" },
  ".tar.gz": { update: false, download: "package" },
};

/** `<os>-<arch>` and what the file is for, from the release job's file name; `null` for the install script. */
function describe(name) {
  const rest = name.slice(prefix.length);
  if (rest === "install.sh") return null;
  const match = /^(windows|darwin|linux)-(x86_64|aarch64)(.*)$/.exec(rest);
  const purpose = match === null ? undefined : purposes[match[3]];
  if (match === null || purpose === undefined) throw new Error(`Unexpected release file ${name}.`);
  const [, os, arch] = match;
  return { platform: `${os}-${arch}`, os, arch, ...purpose };
}

const platforms = {};
const downloads = [];
const sums = [];
for (const name of files) {
  const bytes = fs.readFileSync(path.join(folder, name));
  const sha256 = createHash("sha256").update(bytes).digest("hex");
  sums.push(`${sha256}  ${name}`);
  const file = describe(name);
  if (file === null) continue;
  if (publicKey !== null && file.update) {
    const signatureFile = path.join(folder, `${name}.sig`);
    if (!fs.existsSync(signatureFile)) throw new Error(`${name} has no signature: \`just connector-release-sign\` signs every update.`);
    const signature = fs.readFileSync(signatureFile, "utf8").trim();
    try {
      verifyReleaseSignature({ bytes, signature, publicKey, version });
    } catch (error) {
      if (!(error instanceof ReleaseSignatureError)) throw error;
      console.error(`${name}: ${error.message} No latest.json was written.`);
      process.exit(1);
    }
    platforms[file.platform] = { signature, url: name };
  }
  if (file.download !== null) downloads.push({ os: file.os, arch: file.arch, kind: file.download, file: name, size: bytes.length, sha256 });
}

const write = (name, value) => fs.writeFileSync(path.join(folder, name), `${JSON.stringify(value, null, 2)}\n`);
if (!unsigned) write("latest.json", { version, notes, pub_date: new Date().toISOString(), platforms });
write("downloads.json", { format: "dmw-connector-downloads/1", version, downloads });
fs.writeFileSync(path.join(folder, "SHA256SUMS"), `${sums.join("\n")}\n`);
const manifests = unsigned ? "no latest.json (unsigned)" : `latest.json (${Object.keys(platforms).join(", ")})`;
console.log(`wrote ${manifests}, downloads.json and SHA256SUMS for ${version}`);
