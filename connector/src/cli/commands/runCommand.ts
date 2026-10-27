import { readPairingRecord } from "../../identity/pairingRecord.js";
import type { HubStopReason } from "../../hubClient/connectionStates.js";
import { runConnector } from "../../runtime/connectorRuntime.js";
import { createCommandContext, selectServer, UsageError, type CommonFlags } from "../commandContext.js";
import { printError, printLine } from "../terminal.js";

const stopExplanations: Readonly<Record<HubStopReason, string>> = {
  shutdown: "Stopped.",
  revoked: "This PC was revoked in the web app. Pair it again to use it.",
  replaced: "Another process connected with this PC's identity; this one stops.",
  authentication_refused: "The server refused this PC's identity. Pair it again.",
  protocol_version_unsupported: "The server speaks another protocol version. Update the connector.",
  challenge_origin_mismatch: "The server named another origin than the one this PC paired with; refused.",
};

/** `dmw-connector run`: serve turns until stopped (Ctrl+C). */
export async function runCommand(flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  const pairing = readPairingRecord(server.directory);
  if (pairing === null) throw new UsageError(`This PC is not paired with ${server.origin}. Run: dmw-connector pair ${server.origin}`);

  const stop = new AbortController();
  const onSignal = (): void => { stop.abort(); };
  process.once("SIGINT", onSignal);
  process.once("SIGTERM", onSignal);
  printLine(`Connecting to ${server.origin} as ${pairing.connector_id}. Press Ctrl+C to stop.`);
  const reason = await runConnector(
    {
      configuration: context.configuration,
      configurationFile: context.paths.configurationFile,
      origin: server.origin,
      pairing,
      dataDirectory: context.paths.dataDirectory,
      serverDirectory: server.directory,
      apiKeyStore: context.apiKeys,
      deviceKeyStore: context.deviceKeys,
      logger: context.logger.child({ server: server.origin }),
      onToolConsentRequest: (request) => {
        printLine(`The tool ${request.tool_name} (${request.tool_ref}) asks to run on this PC for the first time; its step failed.`);
        printLine("Approve it on the approval page below, or with `dmw-connector tools approve` in another terminal; then run the step again.");
      },
      onToolAutoApproval: (request, rule) => {
        printLine(`Your rule approved the tool ${request.tool_name} (${request.tool_ref}): ${rule}. Revoke it on the approval page if you disagree.`);
      },
      say: printLine,
    },
    stop.signal,
  );
  (reason === "shutdown" ? printLine : printError)(stopExplanations[reason]);
  return reason === "shutdown" ? 0 : 1;
}
