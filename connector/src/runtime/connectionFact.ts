import fs from "node:fs";
import path from "node:path";

import type { HubConnectionState } from "../hubClient/connectionStates.js";
import { writeJsonFileAtomically } from "../storage/atomicJsonFile.js";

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
