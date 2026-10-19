import { v7 as uuidv7 } from "uuid";

/** A new message ID: canonical, lowercase UUIDv7 text (connector-protocol.md "Envelope"). */
export function newMessageId(): string {
  return uuidv7();
}

/** RFC 3339 UTC with milliseconds, as every timestamp on the wire. */
export function protocolTimestamp(date: Date = new Date()): string {
  return date.toISOString();
}
