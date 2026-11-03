// Signs a built connector release on the PC that holds DMW's updater key, and writes its
// manifests (docs/connector-release.md RE-2; F159). The build runs elsewhere, as a fleet job,
// with the public key only (build-release.mjs); signing is one hash and one Ed25519 signature per
// update file, so it stays here, beside the key (updater-key.mjs).
//
// Usage: node sign-release.mjs <release folder>/<version> [--notes TEXT] [--trusted-public-key-file FILE]
// It signs each update file (`*-setup.exe`, `*.app.tar.gz`) for the folder's version, then runs
// write-release-manifest.mjs, which checks every signature against the key the trays trust
// (tauri.conf.json, or FILE for a test identity's key) and only then writes latest.json.
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";

import { signFile, signingKey } from "./updater-key.mjs";

const scripts = path.dirname(fileURLToPath(import.meta.url));
const { values, positionals } = parseArgs({ allowPositionals: true, options: { notes: { type: "string" }, "trusted-public-key-file": { type: "string" } } });
const [folderArgument] = positionals;
if (folderArgument === undefined) throw new Error("Usage: node sign-release.mjs <release folder>/<version> [--notes TEXT] [--trusted-public-key-file FILE]");
const folder = path.resolve(folderArgument);
const version = path.basename(folder);
if (!/^\d+\.\d+\.\d+$/.test(version)) throw new Error(`${folder} is not a release's version folder (<release folder>/<major.minor.patch>).`);

const prefix = `dmw-connector-${version}-`;
const updates = fs.readdirSync(folder).filter((name) => name.startsWith(prefix) && (name.endsWith("-setup.exe") || name.endsWith(".app.tar.gz")));
if (updates.length === 0) throw new Error(`No update files (${prefix}*-setup.exe, *.app.tar.gz) in ${folder}.`);

const key = signingKey();
for (const name of updates) {
  signFile(key, path.join(folder, name), version);
  console.log(`signed ${name}`);
}
const trusted = values["trusted-public-key-file"] === undefined ? [] : ["--public-key-file", values["trusted-public-key-file"]];
execFileSync(process.execPath, [path.join(scripts, "write-release-manifest.mjs"), ...trusted, folder, version, values.notes ?? `DMW Connector ${version}`], { stdio: "inherit" });
