import path from "node:path";

import { defaultConnectorPaths } from "../../config/paths.js";
import type { ServerOrigin } from "../../config/serverOrigin.js";
import { readLocalPairing, type LocalPairing, type PairingEndReason, type PairingRecord } from "../../identity/pairingRecord.js";
import type { HubStopReason } from "../../hubClient/connectionStates.js";
import { NoDeviceKeyError, runConnector } from "../../runtime/connectorRuntime.js";
import { ConnectorAlreadyRunningError } from "../../runtime/processLock.js";
import { pairingProblemSummary, stoppedStatus, type StatusSummary } from "../../runtime/runtimeStatus.js";
import { createCommandContext, selectServer, UsageError, type CommandContext, type CommonFlags } from "../commandContext.js";
import { migrateAgentSetupsAtStart } from "../setupMigrationAtStart.js";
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
  // Once per installation, before the runtime starts any agent (agent-profiles.md AP-1).
  const configuration = await migrateAgentSetupsAtStart(context);

  const onSignal = (): void => { stop.abort(); };
  process.once("SIGINT", onSignal);
  process.once("SIGTERM", onSignal);
  say(`Connecting to ${server.origin} as ${pairing.connector_id}. Press Ctrl+C to stop.`);
  const reason = await runConnector(
    {
      configuration,
      configurationFile: context.paths.configurationFile,
      origin: server.origin,
      pairing,
      dataDirectory: context.paths.dataDirectory,
      serverDirectory: server.directory,
      apiKeyStore: context.apiKeys,
      deviceKeyStore: context.deviceKeys,
      logger: context.logger.child({ server: server.origin }),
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
    const currentContext = createCommandContext(flags);
    const currentServer = selectServer(currentContext, flags);
    const current = readLocalPairing(currentServer.directory, currentServer.origin, currentContext.deviceKeys);
    const samePairing = currentServer.origin === server.origin && current.kind !== "not_paired" && current.record.connector_id === pairing.connector_id;
    const summary = pairingProblemSummary(current.kind === "ended" ? current.reason : null) ?? { level: "error" as const, label: "Disconnected", detail: samePairing ? stopExplanations[reason] : null };
    tray.publish(stoppedStatus(summary, path.join(currentContext.paths.dataDirectory, "logs"), currentServer.origin));
  }
  (reason === "shutdown" ? say : printError)(stopExplanations[reason]);
  return reason === "shutdown" ? 0 : 1;
}

interface PreparedRun {
  readonly context: CommandContext;
  readonly server: { readonly origin: ServerOrigin; readonly directory: string };
  readonly pairing: PairingRecord;
}

/** A pairing that doesn't count (`readLocalPairing`): `run` starts only with one that does. */
class NotPairedError extends UsageError {
  readonly endedReason: PairingEndReason | null;

  constructor(readonly origin: ServerOrigin, pairing: Exclude<LocalPairing, { readonly kind: "paired" }>) {
    super(`${notPairedReason(origin, pairing)} Run: dmw-connector pair ${origin}`);
    this.endedReason = pairing.kind === "ended" ? pairing.reason : null;
  }
}

function notPairedReason(origin: ServerOrigin, pairing: Exclude<LocalPairing, { readonly kind: "paired" }>): string {
  switch (pairing.kind) {
    case "not_paired":
    case "ended":
      return `This PC is not paired with ${origin}.`;
    case "no_device_key":
      return `This PC has no device key for ${origin}.`;
    case "device_key_mismatch":
      return `This PC's device key for ${origin} is not the one it paired with.`;
  }
}

function prepareRun(flags: CommonFlags): PreparedRun {
  const context = createCommandContext(flags);
  const server = selectServer(context, flags);
  const pairing = readLocalPairing(server.directory, server.origin, context.deviceKeys);
  if (pairing.kind !== "paired") throw new NotPairedError(server.origin, pairing);
  return { context, server, pairing: pairing.record };
}

/** Why `run` could not start, worded for the tray's menu rather than for a terminal. */
function startProblemSummary(error: unknown, flags: CommonFlags): StatusSummary {
  const notConnected: StatusSummary = {
    level: "needs_you",
    label: "Not connected to DMW yet",
    detail: "Open DMW in your browser, go to Connectors and choose Connect this PC.",
  };
  // Paired once, but this PC lost its key (or never had it): pairing again is the way back.
  if (error instanceof NotPairedError) return pairingProblemSummary(error.endedReason) ?? notConnected;
  if (error instanceof NoDeviceKeyError) return notConnected;
  if (error instanceof UsageError && flags.server === undefined && error.message.startsWith("No server")) return notConnected;
  if (error instanceof ConnectorAlreadyRunningError) return { level: "error", label: "Another DMW connector runs on this PC", detail: error.message };
  return { level: "needs_you", label: "The connector's settings need a change", detail: error instanceof Error ? error.message : null };
}
