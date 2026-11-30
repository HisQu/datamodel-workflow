import path from "node:path";

import type { Logger } from "../logging/logger.js";
import type { AccountChangeFailure } from "../protocol/messages.js";
import { readJsonFile, writeJsonFileAtomically } from "../storage/atomicJsonFile.js";

const fileName = "account-changes.json";
const format = "dmw-account-changes/1";

/** Every cause the report knows; a saved one outside it is dropped when read. */
const knownFailures: Readonly<Record<AccountChangeFailure, true>> = {
  sign_out_unsupported: true,
  sign_out_failed: true,
  sign_in_unsupported: true,
  sign_in_timed_out: true,
  sign_in_failed: true,
};

function isAccountChangeFailure(value: unknown): value is AccountChangeFailure {
  return typeof value === "string" && Object.hasOwn(knownFailures, value);
}

/**
 * Why each agent's last sign-in or sign-out failed (IM-CONNECTORS), kept in the server's folder
 * of this connector, so a restart still reports it until the next sign-in or sign-out starts.
 * Only the cause is kept, never the agent's own words. The folder's process lock makes this
 * connector its one writer.
 */
export class AccountChangeFailures {
  private readonly file: string;
  private readonly failures = new Map<string, AccountChangeFailure>();

  constructor(serverDirectory: string, private readonly logger: Logger) {
    this.file = path.join(serverDirectory, fileName);
    let saved: unknown;
    try {
      saved = readJsonFile(this.file);
    } catch {
      logger.log("warn", "account_changes_unreadable");
    }
    const record = typeof saved === "object" && saved !== null ? (saved as { format?: unknown; failures?: unknown }) : null;
    if (record?.format !== format || typeof record.failures !== "object" || record.failures === null) return;
    for (const [agentId, failure] of Object.entries(record.failures)) {
      if (isAccountChangeFailure(failure)) this.failures.set(agentId, failure);
    }
  }

  of(agentId: string): AccountChangeFailure | null {
    return this.failures.get(agentId) ?? null;
  }

  /** Keeps the agent's cause, or that none is open; `false` when it was so already. A file that can't be written leaves it kept for this run. */
  record(agentId: string, failure: AccountChangeFailure | null): boolean {
    if (this.of(agentId) === failure) return false;
    if (failure === null) this.failures.delete(agentId);
    else this.failures.set(agentId, failure);
    try {
      writeJsonFileAtomically(this.file, { format, failures: Object.fromEntries(this.failures) });
    } catch {
      this.logger.log("warn", "account_changes_not_saved", { agent_id: agentId });
    }
    return true;
  }
}
