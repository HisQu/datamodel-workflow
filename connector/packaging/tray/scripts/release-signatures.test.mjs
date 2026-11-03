// What a release must be before its `latest.json` is written (docs/connector-release.md RE-2,
// F159 design note A3, A5, A6, A11): signed by the key the tray trusts, over exactly the file, for
// exactly the version. Real signatures from Tauri's own signer, with throwaway keys in a
// temporary folder that goes on every exit. `node --test` (just check-tray).
import assert from "node:assert/strict";
import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

import { ReleaseSignatureError, keyIdText, verifyReleaseSignature } from "./release-signatures.mjs";

const scripts = path.dirname(fileURLToPath(import.meta.url));
const tauri = path.resolve(scripts, "..", "node_modules", "@tauri-apps", "cli", "tauri.js");
const version = "0.1.7";
const installerName = `dmw-connector-${version}-windows-x86_64-setup.exe`;
let folder;

function signer(...arguments_) {
  execFileSync(process.execPath, [tauri, "signer", ...arguments_], { stdio: "ignore" });
}

function makeKey(name) {
  signer("generate", "--ci", "--password", "", "--write-keys", path.join(folder, name));
  return fs.readFileSync(path.join(folder, `${name}.pub`), "utf8");
}

/** Signs `file` with key `name` as the release signer does; returns the `.sig` text. */
function sign(name, file, signedVersion) {
  signer("sign", "--private-key-path", path.join(folder, name), "--password", "", "--app-version", signedVersion, file);
  return fs.readFileSync(`${file}.sig`, "utf8");
}

let trusted;
let other;
let installer;
let bytes;

before(() => {
  folder = fs.mkdtempSync(path.join(os.tmpdir(), "dmw-release-signatures-"));
  trusted = makeKey("trusted");
  other = makeKey("other");
  installer = path.join(folder, installerName);
  bytes = Buffer.from(Array.from({ length: 4096 }, (_, index) => index % 251));
  fs.writeFileSync(installer, bytes);
});

after(() => {
  fs.rmSync(folder, { recursive: true, force: true });
});

test("a release signed by the trusted key for its version is accepted", () => {
  const signature = sign("trusted", installer, version);
  assert.doesNotThrow(() => verifyReleaseSignature({ bytes, signature, publicKey: trusted, version }));
});

test("a release signed with another key is refused (A5, A11)", () => {
  const signature = sign("other", installer, version);
  assert.throws(() => verifyReleaseSignature({ bytes, signature, publicKey: trusted, version }), ReleaseSignatureError);
  assert.notEqual(keyIdText(trusted), keyIdText(other));
});

test("a changed file is refused (A6)", () => {
  const signature = sign("trusted", installer, version);
  const changed = Buffer.from(bytes);
  changed[100] ^= 1;
  assert.throws(() => verifyReleaseSignature({ bytes: changed, signature, publicKey: trusted, version }), /not the one that was signed/);
});

test("a signature for another version is refused, and so is one whose version was edited (A3)", () => {
  const signature = sign("trusted", installer, "0.1.2");
  assert.throws(() => verifyReleaseSignature({ bytes, signature, publicKey: trusted, version }), /signed for version 0\.1\.2/);
  const text = Buffer.from(signature.trim(), "base64").toString("utf8").replace("version:0.1.2", `version:${version}`);
  const edited = Buffer.from(text, "utf8").toString("base64");
  assert.throws(() => verifyReleaseSignature({ bytes, signature: edited, publicKey: trusted, version }), /trusted comment was changed/);
});

test("the manifest writer names a signature only if the trusted key made it for this version (A11)", () => {
  const release = path.join(folder, "release");
  fs.mkdirSync(release);
  fs.copyFileSync(installer, path.join(release, installerName));
  const trustedFile = path.join(folder, "trusted.pub");
  const write = () => spawnSync(process.execPath, [path.join(scripts, "write-release-manifest.mjs"), "--public-key-file", trustedFile, release, version, "test"], { encoding: "utf8" });

  fs.writeFileSync(path.join(release, `${installerName}.sig`), sign("other", installer, version));
  const refused = write();
  assert.notEqual(refused.status, 0, refused.stdout);
  assert.match(refused.stderr, /another key/);
  assert.equal(fs.existsSync(path.join(release, "latest.json")), false);

  fs.writeFileSync(path.join(release, `${installerName}.sig`), sign("trusted", installer, version));
  const accepted = write();
  assert.equal(accepted.status, 0, accepted.stderr);
  const manifest = JSON.parse(fs.readFileSync(path.join(release, "latest.json"), "utf8"));
  assert.equal(manifest.version, version);
  assert.equal(manifest.platforms["windows-x86_64"].url, installerName);
});
