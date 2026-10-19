import { removePairingRecord } from "../../identity/pairingRecord.js";
import { ProcessLock } from "../../runtime/processLock.js";
import { createCommandContext, selectServer, UsageError, type CommonFlags } from "../commandContext.js";
import { confirm, printLine } from "../terminal.js";

/** `dmw-connector forget`: deletes the local device key; revoking happens in the web app (CN-2). */
export async function forgetCommand(flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  if (ProcessLock.holder(server.directory) !== null) throw new UsageError("Stop the running connector first.");
  if (!(await confirm(`Delete this PC's key for ${server.origin}? It must be paired again afterwards.`))) return 1;
  context.deviceKeys.remove(server.origin);
  removePairingRecord(server.directory);
  context.logger.log("info", "pairing_forgotten", { server: server.origin });
  printLine("Deleted. Revoke the device in the web app as well.");
  return 0;
}
