import { createHash } from "node:crypto";

/**
 * The Git blob ID of bytes: the hash of `blob <length>\0<bytes>`, SHA-1 (40 hex digits) or
 * SHA-256 (64). Project content is a Git store, so this is how a reviewed tool version is
 * named byte for byte, and how a file of a frozen source version is named in its file set.
 */
export function gitBlobIdOfBytes(bytes: Buffer, hexDigits: 40 | 64): string {
  return createHash(hexDigits === 40 ? "sha1" : "sha256")
    .update(`blob ${String(bytes.length)}\0`, "utf8")
    .update(bytes)
    .digest("hex");
}

/** The Git blob ID of a text's UTF-8 bytes. */
export function gitBlobIdOf(text: string, hexDigits: 40 | 64): string {
  return gitBlobIdOfBytes(Buffer.from(text, "utf8"), hexDigits);
}

/** Whether `text` is exactly the blob `expectedBlobId` names. */
export function matchesGitBlobId(text: string, expectedBlobId: string): boolean {
  if (expectedBlobId.length !== 40 && expectedBlobId.length !== 64) return false;
  return gitBlobIdOf(text, expectedBlobId.length) === expectedBlobId;
}

/**
 * Whether a tool file is byte for byte the version its reference (`<item>@<blob ID>`) names. The
 * PC owner's consent is kept by reference, so this binds an approval to the bytes that run: a
 * reference reused for other text fails here (security review H-1).
 */
export function isToolVersionOfItsReference(tool: { readonly ref: string; readonly blob_id: string; readonly text: string }): boolean {
  return tool.ref.endsWith(`@${tool.blob_id}`) && matchesGitBlobId(tool.text, tool.blob_id);
}
