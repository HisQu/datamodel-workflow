import { createHash } from "node:crypto";

import { gitBlobIdOfBytes } from "../gitBlobId.js";

/**
 * A file's bytes by content address, as a file set names them: their SHA-256, or the Git
 * blob ID of a file a frozen source version holds. The connector computes either from the
 * bytes; what the file means is not its concern.
 */
export interface FileDigest {
  readonly algorithm: "sha256" | "git-blob-sha1" | "git-blob-sha256";
  readonly hex: string;
}

const digestPattern = /^(sha256:[0-9a-f]{64}|git-blob-sha1:[0-9a-f]{40}|git-blob-sha256:[0-9a-f]{64})$/;

/** The digest a listing entry names; `null` for anything else. */
export function parsedFileDigest(text: string): FileDigest | null {
  if (!digestPattern.test(text)) return null;
  const colon = text.indexOf(":");
  return { algorithm: text.slice(0, colon) as FileDigest["algorithm"], hex: text.slice(colon + 1) };
}

/** Whether `bytes` are exactly what `digest` names. */
export function matchesFileDigest(bytes: Buffer, digest: FileDigest): boolean {
  switch (digest.algorithm) {
    case "sha256":
      return createHash("sha256").update(bytes).digest("hex") === digest.hex;
    case "git-blob-sha1":
      return gitBlobIdOfBytes(bytes, 40) === digest.hex;
    case "git-blob-sha256":
      return gitBlobIdOfBytes(bytes, 64) === digest.hex;
  }
}

/** The PC cache's key for these bytes: one name per algorithm, so two never meet. */
export function cacheKeyOf(digest: FileDigest): string {
  return `${digest.algorithm}-${digest.hex}`;
}
