import fs from "node:fs";
import path from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

import { hubConnectionStateMachine, type HubConnectionState } from "../hubClient/connectionStates.js";
import type { LocalPairing } from "../identity/pairingRecord.js";
import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";
import { ProcessLock } from "./processLock.js";

/**
 * The running connector's own record of its hub connection, beside its lock in the server's data
 * folder (`connection.json`, C1-F4). `status --wait-connected` reads it, and through that command
 * the install script: "connected" is what this process's hub said, never that a process or a
 * service runs. It holds the hub's own state, the one `runningStatus` words for the tray, and
 * nothing secret.
 */
export interface ConnectionRecord {
  readonly format: typeof recordFormat;
  readonly connector_id: string;
  readonly process_id: number;
  readonly hub: HubConnectionState;
  readonly at: string;
}

const connectionFileName = "connection.json";
const recordFormat = "dmw-connector-connection/1";

/**
 * The record of the process that holds the server's lock: begun right after it takes the lock,
 * written on each hub state, ended when it stops. It never throws: a record it can't write is
 * removed, so a failed write can't leave an older "ready" behind.
 */
export class ConnectionFact {
  private constructor(private readonly file: string, private readonly connectorId: string) {}

  /** A record an earlier process left (one that crashed) goes before this process records anything. */
  static begin(serverDirectory: string, connectorId: string): ConnectionFact {
    const fact = new ConnectionFact(path.join(serverDirectory, connectionFileName), connectorId);
    fact.end();
    return fact;
  }

  /** Whether the state was recorded; `false` means no record is left. */
  record(hub: HubConnectionState): boolean {
    const record: ConnectionRecord = { format: recordFormat, connector_id: this.connectorId, process_id: process.pid, hub, at: new Date().toISOString() };
    try {
      writeJsonFileAtomically(this.file, record);
      return true;
    } catch {
      this.end();
      return false;
    }
  }

  end(): void {
    try {
      fs.rmSync(this.file, { force: true });
    } catch {
      // Nothing more to do: a reader also needs this process to hold the lock.
    }
  }
}

/** The record in a server's data folder; `null` for none, one being replaced, or one in another format. */
export function readConnectionRecord(serverDirectory: string): ConnectionRecord | null {
  let raw: unknown;
  try {
    raw = readJsonFile(path.join(serverDirectory, connectionFileName));
  } catch {
    return null;
  }
  return isConnectionRecord(raw) ? raw : null;
}

/** A pairing that can't connect: every answer of the pairing owner's reader but `paired`. */
export type UnusablePairing = Exclude<LocalPairing, { readonly kind: "paired" }>;

/** Where the current pairing's connector is while no connection is confirmed. */
export type ConnectionPending = "not_running" | "starting" | Exclude<HubConnectionState, "ready">;

export type ConnectionOutcome =
  | { readonly kind: "connected"; readonly connectorId: string }
  | { readonly kind: "pairing_unusable"; readonly pairing: UnusablePairing }
  | { readonly kind: "not_confirmed"; readonly pending: ConnectionPending };

/**
 * Pure: whether the current pairing's connector is connected. Only a record of the live lock
 * holder, for the current pairing's connector ID, with its hub ready, says so. A pairing that
 * can't connect decides at once; anything else is pending.
 */
export function connectionOutcome(pairing: LocalPairing, lockHolder: number | null, record: ConnectionRecord | null): ConnectionOutcome {
  if (pairing.kind !== "paired") return { kind: "pairing_unusable", pairing };
  if (lockHolder === null) return pending("not_running");
  // A record of another process, one that crashed or stopped, is no record.
  if (record === null || record.process_id !== lockHolder) return pending("starting");
  // The lock's process serves another pairing: this one's connector doesn't run.
  if (record.connector_id !== pairing.record.connector_id) return pending("not_running");
  return record.hub === "ready" ? { kind: "connected", connectorId: record.connector_id } : pending(record.hub);
}

/**
 * Reads the facts until they decide, or until `deadlineMilliseconds` passed: then the last
 * pending one. `readPairing` is the pairing owner's reader, so "ended" means what `pair` means.
 */
export async function awaitConnection(input: {
  readonly serverDirectory: string;
  readonly readPairing: () => LocalPairing;
  readonly deadlineMilliseconds: number;
  readonly pollMilliseconds?: number;
}): Promise<ConnectionOutcome> {
  const deadline = Date.now() + input.deadlineMilliseconds;
  const poll = input.pollMilliseconds ?? 1000;
  for (;;) {
    const outcome = connectionOutcome(input.readPairing(), ProcessLock.holder(input.serverDirectory), readConnectionRecord(input.serverDirectory));
    const left = deadline - Date.now();
    if (outcome.kind !== "not_confirmed" || left <= 0) return outcome;
    await sleep(Math.min(poll, left));
  }
}

function pending(state: ConnectionPending): ConnectionOutcome {
  return { kind: "not_confirmed", pending: state };
}

function isConnectionRecord(value: unknown): value is ConnectionRecord {
  if (value === null || typeof value !== "object") return false;
  const record = value as Record<string, unknown>;
  return record["format"] === recordFormat && typeof record["connector_id"] === "string" && Number.isInteger(record["process_id"])
    && hubConnectionStateMachine.isState(record["hub"]) && typeof record["at"] === "string";
}
