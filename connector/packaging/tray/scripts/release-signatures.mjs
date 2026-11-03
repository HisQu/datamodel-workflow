// Checks a connector release's update signature the way the tray's updater checks it before it
// installs anything (tauri-plugin-updater's `verify_signature`, with minisign-verify): signed by
// the one key the tray trusts, over exactly these bytes, for exactly this version
// (`requireSignedVersion`). The release tools run it before a `latest.json` names a signature, so
// a release signed with another key, or for another version, is refused before any tray sees it
// (docs/connector-release.md RE-2; F159 design note A3, A11).
//
// Tauri's signature and public key files are minisign's text, base64-encoded once more:
//   public key: "untrusted comment: …\n" + base64("Ed" + key id (8 bytes) + Ed25519 key (32))
//   signature:  "untrusted comment: …\n" + base64(algorithm (2) + key id (8) + signature (64))
//               + "\ntrusted comment: …\n" + base64(global signature (64)) + "\n"
// Algorithm "ED" signs the file's BLAKE2b-512 hash, "Ed" the file itself; the global signature
// covers the signature and the trusted comment, which carries `version:<v>`.
import { createHash, createPublicKey, verify } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ED25519_SPKI_PREFIX = Buffer.from("302a300506032b6570032100", "hex");
const TRUSTED_COMMENT = "trusted comment: ";

/** The tray's configuration, whose `plugins.updater.pubkey` is the one key every tray trusts. */
export const trayConfiguration = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "src-tauri", "tauri.conf.json");

export class ReleaseSignatureError extends Error {}

/** The public key the tray built from `tauri.conf.json` trusts. */
export function trustedPublicKey() {
  const key = JSON.parse(fs.readFileSync(trayConfiguration, "utf8")).plugins?.updater?.pubkey;
  if (typeof key !== "string" || key.trim() === "") throw new ReleaseSignatureError(`${trayConfiguration} names no updater public key.`);
  return key.trim();
}

function minisignLines(base64Text, what) {
  const text = Buffer.from(base64Text.trim(), "base64").toString("utf8");
  const lines = text.split("\n").map((line) => line.replace(/\r$/, ""));
  if (!lines[0]?.startsWith("untrusted comment: ")) throw new ReleaseSignatureError(`This is not a ${what}.`);
  return lines;
}

/** A public key's id and Ed25519 key, from the base64 text in `tauri.conf.json` or a `.pub` file. */
export function readPublicKey(base64Text) {
  const raw = Buffer.from(minisignLines(base64Text, "minisign public key")[1] ?? "", "base64");
  if (raw.length !== 42 || raw.subarray(0, 2).toString("latin1") !== "Ed") throw new ReleaseSignatureError("This is not a minisign public key.");
  const key = createPublicKey({ key: Buffer.concat([ED25519_SPKI_PREFIX, raw.subarray(10)]), format: "der", type: "spki" });
  return { keyId: raw.subarray(2, 10), key };
}

/** The key id, as minisign prints it, so a person can tell keys apart without seeing them. */
export function keyIdText(base64Text) {
  return Buffer.from(readPublicKey(base64Text).keyId).reverse().toString("hex").toUpperCase();
}

/**
 * Throws `ReleaseSignatureError` unless `signature` (the base64 text of a `.sig` file) was made by
 * the key `publicKey` over `bytes`, for `version`.
 */
export function verifyReleaseSignature({ bytes, signature, publicKey, version }) {
  const trusted = readPublicKey(publicKey);
  const lines = minisignLines(signature, "minisign signature");
  const signed = Buffer.from(lines[1] ?? "", "base64");
  if (signed.length !== 74 || !lines[2]?.startsWith(TRUSTED_COMMENT)) throw new ReleaseSignatureError("This is not a minisign signature.");
  if (!signed.subarray(2, 10).equals(trusted.keyId)) throw new ReleaseSignatureError("It is signed with another key than the one the tray trusts.");
  const algorithm = signed.subarray(0, 2).toString("latin1");
  let message;
  if (algorithm === "ED") message = createHash("blake2b512").update(bytes).digest();
  else if (algorithm === "Ed") message = bytes;
  else throw new ReleaseSignatureError(`Unknown signature algorithm ${JSON.stringify(algorithm)}.`);
  const fileSignature = signed.subarray(10);
  if (!verify(null, message, trusted.key, fileSignature)) throw new ReleaseSignatureError("The file is not the one that was signed.");
  const comment = lines[2].slice(TRUSTED_COMMENT.length);
  const globalSignature = Buffer.from(lines[3] ?? "", "base64");
  if (globalSignature.length !== 64 || !verify(null, Buffer.concat([fileSignature, Buffer.from(comment, "utf8")]), trusted.key, globalSignature)) {
    throw new ReleaseSignatureError("The signature's trusted comment was changed.");
  }
  const signedVersion = comment.split("\t").find((field) => field.startsWith("version:"))?.slice("version:".length);
  if (signedVersion !== version) throw new ReleaseSignatureError(`It is signed for version ${signedVersion ?? "(none)"}, not ${version}.`);
}
