import { v7 as uuidv7 } from "uuid";

/** A new message ID: canonical, lowercase UUIDv7 text (connector-protocol.md "Envelope"). */
export function newMessageId(): string {
  return uuidv7();
}

/** RFC 3339 UTC with milliseconds, as every timestamp on the wire. */
export function protocolTimestamp(date: Date = new Date()): string {
  return date.toISOString();
}

const releaseVersion = /^v?\d{1,9}(?:\.\d{1,9}){0,3}(?:[-+][0-9A-Za-z.-]{1,64})?$/;

/**
 * `text` when it is a plain release version (`0.9.17`, `1.2.0-rc.1`, `v24.3.0`), else
 * `null`: another program's version text reaches the wire only as such a token (D-4).
 */
export function releaseVersionOf(text: string | null | undefined): string | null {
  return text != null && releaseVersion.test(text) ? text : null;
}
