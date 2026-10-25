import { createHash } from "node:crypto";

/**
 * The JSON Canonicalization Scheme form (RFC 8785) both peers hash JSON values in
 * (`dmw.kernel.json_forms.rfc8785` in the server): sorted keys, no whitespace,
 * non-ASCII characters as they are. JSON.stringify already serialises strings, integers,
 * booleans and null the way RFC 8785 asks; keys are sorted by UTF-16 code units, as
 * RFC 8785 §3.2.3 requires.
 */
export function canonicalJsonText(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJsonText).join(",")}]`;
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>;
    // Written out by hand: objects enumerate integer-like keys first, whatever their order.
    const members = Object.keys(record)
      .filter((key) => record[key] !== undefined)
      .sort()
      .map((key) => `${JSON.stringify(key)}:${canonicalJsonText(record[key])}`);
    return `{${members.join(",")}}`;
  }
  return JSON.stringify(value);
}

/** `sha256:` of a text's UTF-8 bytes as they are. */
export function sha256Digest(text: string): string {
  return `sha256:${createHash("sha256").update(text, "utf8").digest("hex")}`;
}

/**
 * A digest over a JSON value: `sha256-jcs:` and the SHA-256 of its RFC 8785 form. The prefix
 * names the form, so it never equals a `sha256:` digest of bytes (Q-133).
 */
export function jcsDigest(value: unknown): string {
  return `sha256-jcs:${createHash("sha256").update(canonicalJsonText(value), "utf8").digest("hex")}`;
}

/** `input_digest` of a turn: the JCS digest of `input` (threads.md T-4). */
export function turnInputDigest(input: unknown): string {
  return jcsDigest(input);
}
