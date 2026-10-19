import path from "node:path";
import { fileURLToPath } from "node:url";

import { CapabilityReporter } from "../capabilities/capabilityReporter.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { ServerOrigin } from "../config/serverOrigin.js";
import type { HubStopReason } from "../hub/connectionStates.js";
import { HubClient } from "../hub/hubClient.js";
import { openWebSocket } from "../hub/hubSocket.js";
import { DeviceIdentity } from "../identity/deviceIdentity.js";
import type { PairingRecord } from "../identity/pairingRecord.js";
import { TurnJournal } from "../journal/turnJournal.js";
import type { Logger } from "../logging/logger.js";
import { connectDmwTools } from "../mcp/dmwToolClient.js";
import { buildConnectorMessage } from "../protocol/envelope.js";
import { newMessageId } from "../protocol/identifiers.js";
import { AcpSessionRegistry } from "../routes/acp/acpSessionRegistry.js";
import { AcpTurnRoute } from "../routes/acp/acpTurnRoute.js";
import { ApiSessionStore } from "../routes/api/apiSessionStore.js";
import { ApiTurnRoute } from "../routes/api/apiTurnRoute.js";
import { createOpenAiCompatibleClient } from "../routes/api/chatCompletionsClient.js";
import { CombinedSessionDirectory } from "../routes/sessionDirectory.js";
import { LocalFirstApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { SecretStore } from "../secrets/secretStore.js";
import { NodeToolRuntime } from "../tools/node/nodeToolRuntime.js";
import { removeLeftoverRunFolders } from "../tools/runFolder.js";
import { ToolRunner } from "../tools/toolRunner.js";
import { interruptedTurnResult, TurnRunner } from "../turns/turnRunner.js";
import { removeLeftoverSessionFolders } from "../workspaces/workingFolders.js";
import { connectorVersion } from "./connectorVersion.js";
import { ProcessLock } from "./processLock.js";

export interface ConnectorRuntimeInput {
  readonly configuration: ConnectorConfiguration;
  readonly origin: ServerOrigin;
  readonly pairing: PairingRecord;
  readonly dataDirectory: string;
  readonly serverDirectory: string;
  readonly apiKeyStore: SecretStore;
  readonly deviceKeyStore: SecretStore;
  readonly logger: Logger;
}

/** The stdio MCP bridge is this program, started again with `mcp-bridge` (CN-7). */
function mcpBridgeCommand(): { command: string; args: string[] } {
  return { command: process.execPath, args: [fileURLToPath(new URL("../cli/main.js", import.meta.url)), "mcp-bridge"] };
}

/**
 * `dmw-connector run`: recovers the journal, discovers capabilities, and serves turns over
 * the hub until stopped. Resolves with the reason the hub stopped.
 */
export async function runConnector(input: ConnectorRuntimeInput, stopSignal: AbortSignal): Promise<HubStopReason> {
  const { configuration, logger } = input;
  const identity = DeviceIdentity.load(input.deviceKeyStore, input.origin);
  if (identity === null) throw new Error("This PC has no device key for that server; pair it again.");
  const lock = ProcessLock.acquire(input.serverDirectory);
  try {
    const journal = TurnJournal.open(path.join(input.serverDirectory, "journal.json"));
    const recovered = journal.recoverInterruptedTurns((record) => interruptedTurnResult(record));
    journal.pruneDelivered(configuration.limits.journal_retention_days);
    removeLeftoverSessionFolders(input.dataDirectory);
    removeLeftoverRunFolders(input.dataDirectory);
    logger.log("info", "connector_starting", { connector_version: connectorVersion, interrupted_turns: recovered.length });

    const apiKeys = new LocalFirstApiKeyResolver(input.apiKeyStore);
    const reporter = new CapabilityReporter({
      configuration,
      connectorVersion,
      probeOptions: {
        dataDirectory: input.dataDirectory,
        connectorVersion,
        initializeTimeoutMilliseconds: configuration.limits.agent_initialize_timeout_seconds * 1000,
      },
      apiKeys,
      createChatClient: createOpenAiCompatibleClient,
      providerRequestTimeoutMilliseconds: configuration.limits.http_request_timeout_seconds * 1000,
    });
    await reporter.discover();

    const hub = new HubClient({
      origin: input.origin,
      connectorId: input.pairing.connector_id,
      identity,
      connectorVersion,
      maximumFrameBytes: configuration.limits.maximum_frame_bytes,
      resultResendMilliseconds: configuration.limits.result_resend_seconds * 1000,
      reconnectInitialDelayMilliseconds: configuration.limits.reconnect_initial_delay_milliseconds,
      reconnectMaximumDelayMilliseconds: configuration.limits.reconnect_maximum_delay_milliseconds,
      openSocket: openWebSocket,
      logger: logger.child({ component: "hub" }),
    });
    let runner: TurnRunner | null = null;
    const acpSessions = new AcpSessionRegistry((sessionKey, reason) => runner?.reportSessionClosed(sessionKey, reason));
    const apiSessions = new ApiSessionStore();
    const sessions = new CombinedSessionDirectory([acpSessions, apiSessions]);
    runner = new TurnRunner({
      configuration,
      journal,
      sessions,
      agentIsReady: (agentId) => reporter.agentIsReady(agentId),
      agentProcessCount: () => acpSessions.processCount,
      outbound: hub,
      logger: logger.child({ component: "turns" }),
      tools: new ToolRunner({
        dataDirectory: input.dataDirectory,
        runtimes: [new NodeToolRuntime()],
        stderrLogBytes: configuration.limits.maximum_tool_stderr_log_bytes,
        logger: logger.child({ component: "tools" }),
      }),
      routes: {
        agent: new AcpTurnRoute({
          configuration,
          dataDirectory: input.dataDirectory,
          connectorVersion,
          mcpBridge: mcpBridgeCommand(),
          skillServerKeys: input.apiKeyStore,
          registry: acpSessions,
          agentObservations: reporter,
          logger: logger.child({ component: "acp" }),
        }),
        apiKey: new ApiTurnRoute({
          configuration,
          sessions: apiSessions,
          apiKeys,
          createChatClient: createOpenAiCompatibleClient,
          connectTools: connectDmwTools,
        }),
      },
    });
    const turnRunner = runner;
    reporter.onChange(() => {
      const messageId = newMessageId();
      hub.send(buildConnectorMessage("capabilities.changed", { report: reporter.buildReport(messageId) }, null, messageId));
    });
    hub.onStateChange((state) => { logger.log("info", "hub_state", { state }); });
    hub.start({
      hello: (reportMessageId) => ({
        report: reporter.buildReport(reportMessageId),
        running_turns: turnRunner.runningTurns(),
        live_agent_sessions: sessions.liveSessionKeys(),
        pending_result_turn_ids: journal.pendingResults().map((result) => result.turn_id),
      }),
      heartbeat: () => ({
        running_turn_ids: turnRunner.runningTurns().map((turn) => turn.turn_id),
        free_turn_slots: turnRunner.freeTurnSlots(),
      }),
      resendPendingResults: () => { turnRunner.resendPendingResults(); },
      handle: (message) => {
        switch (message.type) {
          case "turn.start":
            turnRunner.handleTurnStart(message);
            return;
          case "turn.cancel":
            turnRunner.handleTurnCancel(message);
            return;
          case "turn.finished.ack":
            turnRunner.handleTurnFinishedAck(message);
            return;
          case "agent_session.close":
            void turnRunner.handleAgentSessionClose(message);
            return;
          case "capabilities.refresh":
            void reporter.refreshModels(message.payload.agent_id);
            return;
          default:
            return;
        }
      },
    });

    stopSignal.addEventListener("abort", () => { hub.stop("shutdown"); }, { once: true });
    const reason = await hub.stopped();
    logger.log("info", "connector_stopping", { reason });
    await turnRunner.stopAll();
    await sessions.closeAll();
    return reason;
  } finally {
    lock.release();
  }
}
