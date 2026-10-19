import fs from "node:fs";
import path from "node:path";

import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";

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
  writeJsonFileAtomically(path.join(serverDirectory, pairingFileName), record);
}

export function removePairingRecord(serverDirectory: string): void {
  fs.rmSync(path.join(serverDirectory, pairingFileName), { force: true });
}


function isPairingRecord(value: unknown): value is PairingRecord {
  if (value === null || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return ["server_origin", "connector_id", "public_key", "paired_at"].every((key) => typeof record[key] === "string");
}
