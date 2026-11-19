import { v7 as uuidv7 } from "uuid";

/** A new message ID: canonical, lowercase UUIDv7 text (connector-protocol.md "Envelope"). */
export function newMessageId(): string {
  return uuidv7();
}

/** RFC 3339 UTC with milliseconds, as every timestamp on the wire. */
export function protocolTimestamp(date: Date = new Date()): string {
  return date.toISOString();
}

/**
 * The numeric core (`v` allowed, as Node's), a Python pre-release (`rc1`), and at most one
 * pre-release or build part of the forms uv, Claude Code, Codex and npm print: one word of
 * up to 12 letters with up to 8 digits (`-alpha.3`, `-nightly.20251115`), or up to 8 digits
 * (`+12`, a uv build past its tag). A longer or mixed token does not pass.
 */
const releaseVersion = /^v?\d{1,6}(?:\.\d{1,6}){0,3}(?:(?:a|b|rc)\d{1,3})?(?:[-+](?:[A-Za-z]{1,12}(?:\.?\d{1,8})?|\d{1,8}))?$/;

/**
 * `text` when it is a release version (`0.9.17`, `1.2.0-rc.1`, `v24.3.0`), else `null`:
 * another program's version reaches the wire only as such a short, bounded token (D-4).
 */
export function releaseVersionOf(text: string | null | undefined): string | null {
  return text != null && releaseVersion.test(text) ? text : null;
}
