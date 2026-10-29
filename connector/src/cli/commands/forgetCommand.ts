import { ConfigurationWriter } from "../../config/configurationWriter.js";
import { ConfigurationError } from "../../config/loadConfiguration.js";
import { clearActiveServer, removePairingRecord } from "../../identity/pairingRecord.js";
import { ProcessLock } from "../../runtime/processLock.js";
import { createCommandContext, selectServer, UsageError, type CommonFlags } from "../commandContext.js";
import { confirm, printLine } from "../terminal.js";

/**
 * `dmw-connector forget`: deletes the local device key and removes what pairing added, the pairing
 * record and the server's `[[servers]]` entry (F118); revoking happens in the web app (CN-2).
 */
export async function forgetCommand(flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  if (ProcessLock.holder(server.directory) !== null) throw new UsageError("Stop the running connector first.");
  if (!(await confirm(`Delete this PC's key for ${server.origin}? It must be paired again afterwards.`))) return 1;
  context.deviceKeys.remove(server.origin);
  removePairingRecord(server.directory);
  clearActiveServer(context.paths.dataDirectory, server.origin);
  context.logger.log("info", "pairing_forgotten", { server: server.origin });
  try {
    new ConfigurationWriter(context.paths.configurationFile).removeServer(server.origin);
  } catch (error) {
    if (!(error instanceof ConfigurationError)) throw error;
    printLine(`Deleted the key, but ${error.problems.join("; ")} (${error.configurationFile}).`);
    return 1;
  }
  printLine("Deleted. Revoke the device in the web app as well.");
  return 0;
}
