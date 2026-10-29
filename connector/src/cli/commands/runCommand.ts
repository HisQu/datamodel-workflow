import path from "node:path";

import { defaultConnectorPaths } from "../../config/paths.js";
import type { ServerOrigin } from "../../config/serverOrigin.js";
import { readPairingRecord, type PairingRecord } from "../../identity/pairingRecord.js";
import type { HubStopReason } from "../../hubClient/connectionStates.js";
import { NoDeviceKeyError, runConnector } from "../../runtime/connectorRuntime.js";
import { ConnectorAlreadyRunningError } from "../../runtime/processLock.js";
import { pairingProblemSummary, stoppedStatus, type StatusSummary } from "../../runtime/runtimeStatus.js";
import { lastConnectorStop } from "../../logging/logger.js";
import { createCommandContext, selectServer, UsageError, type CommandContext, type CommonFlags } from "../commandContext.js";
import { printError, printLine } from "../terminal.js";
import { TrayChannel } from "../trayChannel.js";

const stopExplanations: Readonly<Record<HubStopReason, string>> = {
  shutdown: "Stopped.",
  revoked: "This PC was revoked in the web app. Pair it again to use it.",
  replaced: "Another process connected with this PC's identity; this one stops.",
  authentication_refused: "The server refused this PC's identity. Pair it again.",
  protocol_version_unsupported: "The server speaks another protocol version. Update the connector.",
  challenge_origin_mismatch: "The server named another origin than the one this PC paired with; refused.",
};

/** `dmw-connector run`: serve turns until stopped (Ctrl+C, or the tray with `--tray`). */
export async function runCommand(flags: CommonFlags & { readonly tray?: boolean | undefined }): Promise<number> {
  const stop = new AbortController();
  // With the tray, stdout is its channel: lines meant for a terminal go nowhere (plan CI-4.7).
  const tray = flags.tray === true ? new TrayChannel(() => { stop.abort(); }) : null;
  try {
    return await runWith(flags, tray, stop);
  } finally {
    // Whatever ended the run, stdin no longer keeps the process alive.
    tray?.close();
  }
}

async function runWith(flags: CommonFlags, tray: TrayChannel | null, stop: AbortController): Promise<number> {
  const say = tray === null ? printLine : (): void => undefined;
  let prepared: PreparedRun;
  try {
    prepared = prepareRun(flags);
  } catch (error) {
    tray?.publish(stoppedStatus(startProblemSummary(error, flags), path.join(defaultConnectorPaths().dataDirectory, "logs"), error instanceof NotPairedError ? error.origin : null));
    throw error;
  }
  const { context, server, pairing } = prepared;

  const onSignal = (): void => { stop.abort(); };
  process.once("SIGINT", onSignal);
  process.once("SIGTERM", onSignal);
  say(`Connecting to ${server.origin} as ${pairing.connector_id}. Press Ctrl+C to stop.`);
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
        say(`${request.tool_name} is waiting for your approval on this PC.`);
        say(`Approve it on the approval page below, or with \`dmw-connector tools approve --server ${server.origin}\` in another terminal. The step continues automatically after approval.`);
      },
      say,
      ...(tray === null ? {} : { tray }),
    },
    stop.signal,
  ).catch((error: unknown) => {
    // A refusal at the runtime's own start (no device key) reaches the tray as prepareRun's do.
    if (error instanceof NoDeviceKeyError) tray?.publish(stoppedStatus(startProblemSummary(error, flags), path.join(context.paths.dataDirectory, "logs")));
    throw error;
  });
  if (tray !== null && reason !== "shutdown") {
    const logFolder = path.join(context.paths.dataDirectory, "logs");
    const currentPairing = readPairingRecord(server.directory);
    const lastStop = lastConnectorStop(logFolder, context.configuration.logging.files_kept, server.origin, currentPairing?.connector_id ?? null);
    const summary = pairingProblemSummary(lastStop) ?? { level: "error" as const, label: "Disconnected", detail: lastStop === reason ? stopExplanations[reason] : null };
    tray.publish(stoppedStatus(summary, logFolder, server.origin));
  }
  (reason === "shutdown" ? say : printError)(stopExplanations[reason]);
  return reason === "shutdown" ? 0 : 1;
}

interface PreparedRun {
  readonly context: CommandContext;
  readonly server: { readonly origin: ServerOrigin; readonly directory: string };
  readonly pairing: PairingRecord;
}

class NotPairedError extends UsageError {
  constructor(readonly origin: ServerOrigin, readonly lastStop: string | null) {
    super(`This PC is not paired with ${origin}. Run: dmw-connector pair ${origin}`);
  }
}

function prepareRun(flags: CommonFlags): PreparedRun {
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  const pairing = readPairingRecord(server.directory);
  const lastStop = lastConnectorStop(path.join(context.paths.dataDirectory, "logs"), context.configuration.logging.files_kept, server.origin, pairing?.connector_id ?? null);
  if (pairing === null || lastStop === "authentication_refused" || lastStop === "revoked") throw new NotPairedError(server.origin, lastStop);
  return { context, server, pairing };
}

/** Why `run` could not start, worded for the tray's menu rather than for a terminal. */
function startProblemSummary(error: unknown, flags: CommonFlags): StatusSummary {
  const notConnected: StatusSummary = {
    level: "needs_you",
    label: "Not connected to DMW yet",
    detail: "Open DMW in your browser, go to Connectors and choose Connect this PC.",
  };
  // Paired once, but this PC lost its key (or never had it): pairing again is the way back.
  if (error instanceof NotPairedError) return pairingProblemSummary(error.lastStop) ?? notConnected;
  if (error instanceof NoDeviceKeyError) return notConnected;
  if (error instanceof UsageError && flags.server === undefined && error.message.startsWith("No server")) return notConnected;
  if (error instanceof ConnectorAlreadyRunningError) return { level: "error", label: "Another DMW connector runs on this PC", detail: error.message };
  return { level: "needs_you", label: "The connector's settings need a change", detail: error instanceof Error ? error.message : null };
}
