import { createHash } from "node:crypto";

/**
 * The JSON Canonicalization Scheme form (RFC 8785) the server hashes a turn's input in
 * (`turn_input_digest` in the server's connector-hub codec): sorted keys, no whitespace,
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

export function sha256Digest(text: string): string {
  return `sha256:${createHash("sha256").update(text, "utf8").digest("hex")}`;
}

/** `input_digest` of a turn: `sha256:` of the canonical JSON of `input` (threads.md T-4). */
export function turnInputDigest(input: unknown): string {
  return sha256Digest(canonicalJsonText(input));
}
