import fs from "node:fs";
import path from "node:path";

import type { SecretStore } from "../secrets/secretStore.js";
import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";
import { DeviceIdentity } from "./deviceIdentity.js";

/** What the connector remembers about a pairing; nothing in it is secret. */
export interface PairingRecord {
  readonly server_origin: string;
  readonly connector_id: string;
  readonly public_key: string;
  readonly paired_at: string;
}

const pairingFileName = "pairing.json";

export function readPairingRecord(serverDirectory: string): PairingRecord | null {
  const raw = readJsonFile(path.join(serverDirectory, pairingFileName));
  return isPairingRecord(raw) ? raw : null;
}

export function writePairingRecord(serverDirectory: string, record: PairingRecord): void {
  fs.mkdirSync(serverDirectory, { recursive: true });
  const currentEnd = `pairing-ended-${encodeURIComponent(record.connector_id)}.json`;
  // Capture before publishing: a newer pairing may finish while this cleanup waits.
  const earlierEnds = fs.readdirSync(serverDirectory, { withFileTypes: true })
    .filter((entry) => entry.isFile() && entry.name.startsWith("pairing-ended-") && entry.name.endsWith(".json") && entry.name !== currentEnd)
    .map((entry) => entry.name);
  writeJsonFileAtomically(path.join(serverDirectory, pairingFileName), record);
  for (const name of earlierEnds) fs.rmSync(path.join(serverDirectory, name), { force: true });
}

export type PairingEndReason = "authentication_refused" | "revoked";

/** A refused identity stays ended even if another process has already paired its replacement. */
export function recordPairingEnd(serverDirectory: string, connectorId: string, reason: PairingEndReason): void {
  writeJsonFileAtomically(path.join(serverDirectory, `pairing-ended-${encodeURIComponent(connectorId)}.json`), { reason, at: new Date().toISOString() });
}

/** The current pairing's terminal fact, independent of diagnostic log retention. */
export function readPairingEndReason(serverDirectory: string, connectorId: string | null): PairingEndReason | null {
  if (connectorId === null) return null;
  const raw = readJsonFile(path.join(serverDirectory, `pairing-ended-${encodeURIComponent(connectorId)}.json`));
  if (raw === null || typeof raw !== "object") return null;
  const { reason, at } = raw as Record<string, unknown>;
  return (reason === "authentication_refused" || reason === "revoked") && typeof at === "string" ? reason : null;
}

/**
 * Whether this PC holds a pairing with a server that it may use (connector.md CN-2): only `paired`
 * counts. `pair --if-not-paired`, `run` and `status` all answer from it.
 */
export type LocalPairing =
  | { readonly kind: "paired"; readonly record: PairingRecord }
  | { readonly kind: "not_paired" }
  | { readonly kind: "ended"; readonly record: PairingRecord; readonly reason: PairingEndReason }
  | { readonly kind: "no_device_key"; readonly record: PairingRecord }
  | { readonly kind: "device_key_mismatch"; readonly record: PairingRecord };

/**
 * The pairing with `origin` in its server folder counts when its record names that server, no
 * ending is recorded for its connector ID, and the device key this PC holds for the server is the
 * record's. The keychain is asked last, only about a pairing that could still count: an unpaired
 * or ended server answers without one. A keychain that can't be read throws, as the port does.
 */
export function readLocalPairing(serverDirectory: string, origin: string, deviceKeys: SecretStore): LocalPairing {
  const record = readPairingRecord(serverDirectory);
  if (record === null || record.server_origin !== origin) return { kind: "not_paired" };
  const reason = readPairingEndReason(serverDirectory, record.connector_id);
  if (reason !== null) return { kind: "ended", record, reason };
  const held = DeviceIdentity.load(deviceKeys, origin);
  if (held === null) return { kind: "no_device_key", record };
  return held.publicKeyBase64Url() === record.public_key ? { kind: "paired", record } : { kind: "device_key_mismatch", record };
}

export function removePairingRecord(serverDirectory: string): void {
  fs.rmSync(path.join(serverDirectory, pairingFileName), { force: true });
}

const activeServerFileName = "active-server.json";

/**
 * The server this PC paired with last, recorded when a pairing succeeds (F118): with several
 * servers, the one a command serves without `--server`. Recorded, not read from clocks, so a clock
 * that was wrong at one pairing can't pick the other server.
 */
export function writeActiveServer(dataDirectory: string, origin: string): void {
  writeJsonFileAtomically(path.join(dataDirectory, activeServerFileName), { server_origin: origin });
}

export function readActiveServer(dataDirectory: string): string | null {
  const raw = readJsonFile(path.join(dataDirectory, activeServerFileName));
  const origin = raw !== null && typeof raw === "object" ? (raw as Record<string, unknown>)["server_origin"] : undefined;
  return typeof origin === "string" ? origin : null;
}

/** Forgetting the active server clears the record; forgetting another leaves it. */
export function clearActiveServer(dataDirectory: string, origin: string): void {
  if (readActiveServer(dataDirectory) === origin) fs.rmSync(path.join(dataDirectory, activeServerFileName), { force: true });
}


function isPairingRecord(value: unknown): value is PairingRecord {
  if (value === null || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return ["server_origin", "connector_id", "public_key", "paired_at"].every((key) => typeof record[key] === "string");
}
