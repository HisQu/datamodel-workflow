import { createHash } from "node:crypto";

import { jcsDigest } from "../protocol/canonicalJson.js";
import type { SdkFile } from "./runFolder.js";

/**
 * The identity of the tool SDK a run brings: `sha256-jcs:` of `{file name: "sha256:<its
 * UTF-8 bytes>"}`, computed here from the files themselves, never taken from the server. It is
 * what the PC owner approves (design T-1 (a)) and what `turn.finished` reports; the server
 * computes the same from the lock of the SDK it sent.
 */
export function sdkDigestOf(files: readonly SdkFile[]): string {
  return jcsDigest(Object.fromEntries(files.map((file) => [file.name, `sha256:${createHash("sha256").update(file.text, "utf8").digest("hex")}`])));
}
