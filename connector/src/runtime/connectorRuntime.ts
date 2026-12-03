import path from "node:path";

import { startApprovalPage, type RunningApprovalPage } from "../approvalPage/runningApprovalPage.js";
import { removeLeftoverProbeFolders } from "../capabilities/agentProbe.js";
import { CapabilityReporter } from "../capabilities/capabilityReporter.js";
import { AgentAccounts } from "../agentAccounts/agentAccounts.js";
import { FactStore } from "../capabilities/facts/factStore.js";
import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { ServerOrigin } from "../config/serverOrigin.js";
import type { HubConnectionState, HubStopReason } from "../hubClient/connectionStates.js";
import { HubClient } from "../hubClient/hubClient.js";
import { openWebSocket } from "../hubClient/hubSocket.js";
import { createConnectorGta } from "../gta/connectorGta.js";
import type { GtaSidecar } from "../gta/gtaSidecar.js";
import { DeviceIdentity } from "../identity/deviceIdentity.js";
import { recordPairingEnd, type PairingRecord } from "../identity/pairingRecord.js";
import { TurnJournal } from "../journal/turnJournal.js";
import type { Logger } from "../logging/logger.js";
import { connectDmwTools } from "../mcp/dmwToolClient.js";
import { buildConnectorMessage } from "../protocol/envelope.js";
import { newMessageId } from "../protocol/identifiers.js";
import { agentSessionEvictionFeature, runBoxesFeature, toolModelProvisioningFeature, toolRunsFeature, type PageOpening, type PageSection, type ToolApprovalOutcome } from "../protocol/messages.js";
import { AcpSessionRegistry } from "../routes/acp/acpSessionRegistry.js";
import { AcpTurnRoute } from "../routes/acp/acpTurnRoute.js";
import { ApiSessionStore } from "../routes/apiKey/apiSessionStore.js";
import { ApiTurnRoute } from "../routes/apiKey/apiTurnRoute.js";
import { CombinedSessionDirectory } from "../routes/sessionDirectory.js";
import { LocalFirstApiKeyResolver } from "../secrets/apiKeyResolver.js";
import type { SecretStore } from "../secrets/secretStore.js";
import { ToolConsentStore } from "../tools/consent/consentStore.js";
import { toolConsentGate } from "../tools/consent/toolConsent.js";
import { answerFromWebApp } from "../tools/consent/webAppAnswers.js";
import { offeredToolRuntimes } from "../tools/offeredToolRuntimes.js";
import { UvProgram } from "../tools/python/uvProgram.js";
import { ApiKeyPageControl } from "./apiKeyPageControl.js";
import { gtaInstaller } from "../gta/gtaInstallation.js";
import { removeLeftoverRunFolders } from "../tools/runFolder.js";
import { ToolRunner } from "../tools/toolRunner.js";
import { interruptedTurnResult, TurnRunner } from "../turns/turnRunner.js";
import { WorkspaceManager } from "../workspaces/hosted/workspaceManager.js";
import { RunBoxes } from "../workspaces/runBoxes.js";
import { httpSkillFetcher } from "../turns/skillFetch.js";
import { removeLeftoverSessionFolders } from "../workspaces/workingFolders.js";
import { connectorVersion } from "../config/connectorVersion.js";
import { selfCommand } from "../packaged/packagedRuntime.js";
import { PinnedDownloads } from "../packaged/pinnedDownloads.js";
import { ProcessLock } from "./processLock.js";
import { runningStatus, stoppingStatus, type ConnectorStatus } from "./runtimeStatus.js";
import { stopDeadlineMilliseconds } from "./boundedEnd.js";
import { liveProcessTreeCount } from "../childProcess/processTree.js";
import { RuntimeAgentControl } from "./runtimeAgentControl.js";
import { runtimeToolControl } from "./runtimeToolControl.js";
import { repeatWithoutOverlap } from "../timing/repeating.js";

export interface ConnectorRuntimeInput {
  readonly configuration: ConnectorConfiguration;
  /** Where `configuration` came from; the PC's own page writes agent changes there (F49). */
  readonly configurationFile: string;
  readonly origin: ServerOrigin;
  readonly pairing: PairingRecord;
  readonly dataDirectory: string;
  readonly serverDirectory: string;
  readonly apiKeyStore: SecretStore;
  readonly deviceKeyStore: SecretStore;
  readonly logger: Logger;
  /** Lines for the person at the terminal: the approval page's address and sign-in links. */
  readonly say?: (line: string) => void;
  /** The tray's channel (`run --tray`, plan CI-4.4): the status as it changes, and its requests. */
  readonly tray?: TrayLink;
}

/** What the tray may ask of the running connector. */
export interface RuntimeControls {
  openPage(section: PageSection): Promise<PageOpening>;
  checkAgents(): void;
  /** Takes no new turn, then stops once the running ones finished: no turn is cancelled (an update). */
  stopWhenIdle(): void;
}

export interface TrayLink {
  /** Called with each new status; never with the same status twice in a row. */
  publish(status: ConnectorStatus): void;
  /** Called once the connector can answer the tray's requests. */
  attach(controls: RuntimeControls): void;
  /** The owner chose Update on the Connectors page (F159): the tray installs the newer release. */
  installUpdate(): void;
}

/** How often the status is looked at for the tray: turns, approvals and agents change without an event. */
const statusCheckMilliseconds = 2000;

/** How often the running connector looks for facts another process recorded. */
const factStoreCheckMilliseconds = 2000;
/** How often it looks whether an agent's program was installed, removed or updated (a stat each). */
const agentProgramCheckMilliseconds = 30_000;
/** How often an idle agent's LLMs and the API routes' listings are checked for newly released ones. */
const modelCheckMilliseconds = 60 * 60_000;

/** The stdio MCP bridge is this program, started again with `mcp-bridge` (CN-7). */
function mcpBridgeCommand(): { command: string; args: string[] } {
  const bridge = selfCommand(["mcp-bridge"]);
  return { command: bridge.command, args: [...bridge.args] };
}

/** The server `run` serves has no device key on this PC: an answer the person acts on, shown plainly (F118). */
export class NoDeviceKeyError extends Error {
  constructor(readonly origin: string) {
    super(`This PC has no device key for ${origin}; pair it again.`);
  }
}

/**
 * `dmw-connector run`: recovers the journal, discovers capabilities, and serves turns over
 * the hub until stopped. Resolves with the reason the hub stopped.
 */
export async function runConnector(input: ConnectorRuntimeInput, stopSignal: AbortSignal): Promise<HubStopReason> {
  const { configuration, logger } = input;
  const identity = DeviceIdentity.load(input.deviceKeyStore, input.origin);
  if (identity === null) throw new NoDeviceKeyError(input.origin);
  const lock = ProcessLock.acquire(input.serverDirectory);
  let approvalPage: RunningApprovalPage | null = null;
  let agentControl: RuntimeAgentControl | null = null;
  let gtaToStop: GtaSidecar | null = null;
  // One installation per destination, for the agents' bundled programs and uv alike (BA10-04).
  const downloads = new PinnedDownloads({ logger: logger.child({ component: "downloads" }) });
  // Work started in the background, each with its failure logged; the connector ends only after it.
  const background = new Set<Promise<void>>();
  const inBackground = (task: Promise<void>, event: string): void => {
    const handled: Promise<void> = task.catch(() => { logger.log("error", event); }).finally(() => { background.delete(handled); });
    background.add(handled);
  };
  // The one exception: an agent probe may wait 30 s a step, past the tray's 10 s, so the end does not wait for it; `run` kills its adapter once the run ended (boundedEnd).
  const agentProbeInBackground = (task: Promise<void>, event: string): void => { task.catch(() => { logger.log("error", event); }); };
  // What the end waits for, from the moment the stop is asked for, during the start too (E1).
  let turnsRunning = (): number => 0;
  const publishStopping = (): void => {
    input.tray?.publish(stoppingStatus({ server: input.origin, turnsRunning: turnsRunning(), programsRunning: liveProcessTreeCount(), withinSeconds: stopDeadlineMilliseconds / 1000, logFolder: path.join(input.dataDirectory, "logs") }));
  };
  if (stopSignal.aborted) publishStopping();
  else stopSignal.addEventListener("abort", publishStopping, { once: true });
  try {
    const journal = TurnJournal.open(path.join(input.serverDirectory, "journal.json"));
    const recovered = journal.recoverInterruptedTurns((record) => interruptedTurnResult(record));
    journal.pruneDelivered(configuration.limits.journal_retention_days);
    removeLeftoverSessionFolders(input.dataDirectory);
    removeLeftoverRunFolders(input.dataDirectory);
    removeLeftoverProbeFolders(input.dataDirectory);
    const runBoxes = new RunBoxes(
      input.dataDirectory,
      configuration,
      httpSkillFetcher(configuration.limits.http_request_timeout_seconds * 1000, configuration.limits.maximum_skill_folder_megabytes * 1024 * 1024),
      // The hub is made below; boxes are opened only for its turns.
      () => hub.agrees(runBoxesFeature),
    );
    await runBoxes.removeStale(configuration.limits.run_box_retention_days);
    logger.log("info", "connector_starting", { connector_version: connectorVersion, interrupted_turns: recovered.length });

    const apiKeys = new LocalFirstApiKeyResolver(input.apiKeyStore);
    // One uv for GTA and Python tools, also with Python tools off (BA12-04).
    const uv = UvProgram.ofConnector(input.dataDirectory, downloads);
    // Started on first use of an API-key route, and stopped with the connector (ADR-0020).
    // One installer for every GTA of this connector, the key checks' included (W-06).
    const gtaInstall = gtaInstaller(configuration, input.dataDirectory, logger.child({ component: "gta" }), uv);
    const gta = createConnectorGta(configuration, input.dataDirectory, apiKeys, logger, uv, gtaInstall);
    gtaToStop = gta;
    gta.onStateChange((state) => { logger.log("info", "gta_state", { state }); });
    const factStore = new FactStore(input.dataDirectory);
    const unsupportedFacts = factStore.unsupportedFormat();
    // Kept as it is, unused and unwritten: probed and observed facts are not stored this run (R3-8).
    if (unsupportedFacts !== null) logger.log("warn", "capability_facts_format_unsupported", { format: unsupportedFacts });
    const consentStore = new ToolConsentStore(input.serverDirectory);
    const initializeTimeoutMilliseconds = configuration.limits.agent_initialize_timeout_seconds * 1000;
    // Each agent's account state; failed sign-ins and sign-outs are kept across restarts (connector.md).
    const accounts = new AgentAccounts(configuration.agents, path.join(input.serverDirectory, "account-changes.json"), logger.child({ component: "accounts" }));
    agentControl = new RuntimeAgentControl({
      configuration,
      configurationFile: input.configurationFile,
      accounts,
      signIn: { dataDirectory: input.dataDirectory, connectorVersion, initializeTimeoutMilliseconds },
      downloads,
      logger: logger.child({ component: "agents" }),
    });
    const toolRuntimes = offeredToolRuntimes(configuration, input.dataDirectory, logger, uv);
    // A key typed on this PC's own page is checked, stored, and the routes reported again (DR-C-08).
    let reportKeys = (): void => undefined;
    const keyControl = new ApiKeyPageControl({ configuration, dataDirectory: input.dataDirectory, store: input.apiKeyStore, keys: apiKeys, logger: logger.child({ component: "api_keys" }), uv, install: gtaInstall, afterStored: () => { reportKeys(); } });
    await keyControl.readPresence();
    const page = await startApprovalPage(configuration.tool_consent, consentStore, input.serverDirectory, input.origin, logger, input.say ?? (() => undefined), undefined, agentControl, runtimeToolControl(toolRuntimes.uv), keyControl);
    approvalPage = page;
    const reporter = new CapabilityReporter({
      configuration,
      connectorVersion,
      probeOptions: {
        dataDirectory: input.dataDirectory,
        connectorVersion,
        initializeTimeoutMilliseconds,
        logger: logger.child({ component: "capabilities" }),
      },
      apiKeys,
      factStore,
      gta,
      approvalPageUrl: page.url,
      accounts,
      serverKnowsSandboxed: () => hub.agrees(runBoxesFeature),
    });
    agentControl.attach(reporter);
    // API routes are checked in the background: the first start installs GTA (ADR-0020).
    await reporter.discoverAgents();
    agentControl.downloadChosenPrograms();
    inBackground(reporter.refreshApiRoutes(), "api_route_discovery_failed");
    reportKeys = () => {
      // GTA reads the new key now, not at its next periodic check, and lists past its cache.
      gta.keysChanged();
      inBackground(reporter.refreshApiRoutes(true), "api_route_discovery_failed");
    };
    // A probe must never end the connector (F-1).
    agentProbeInBackground(reporter.observeUnknownModels(), "model_observation_failed");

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
      underTray: input.tray !== undefined,
    });
    let runner: TurnRunner | null = null;
    const acpSessions = new AcpSessionRegistry((sessionKey, reason) => runner?.reportSessionClosed(sessionKey, reason), configuration.limits, () => hub.agrees(agentSessionEvictionFeature));
    const apiSessions = new ApiSessionStore();
    const sessions = new CombinedSessionDirectory([acpSessions, apiSessions]);
    runner = new TurnRunner({
      configuration,
      serverOrigin: input.origin,
      // A waiting tool is answered in the web app's Run (Johannes, 3 Nov 18:47): nothing opens
      // or prints on this PC, the log keeps the line.
      toolConsent: toolConsentGate(consentStore, {
        onRequest: (request) => {
          logger.log("info", "tool_consent_requested", { tool_ref: request.tool_ref, project_id: request.project_id });
        },
      }),
      journal,
      sessions,
      agentIsReady: (agentId, setup) => reporter.agentStatus(agentId, setup).status === "ready",
      agentSlots: acpSessions,
      reportsModelDownload: () => hub.agrees(toolModelProvisioningFeature),
      outbound: hub,
      runBoxes,
      logger: logger.child({ component: "turns" }),
      tools: new ToolRunner({
        dataDirectory: input.dataDirectory,
        ...(configuration.cache === undefined ? {} : { maximumFileCacheBytes: configuration.cache.maximum_megabytes * 1024 * 1024 }),
        runtimes: toolRuntimes.runtimes,
        stderrLogBytes: configuration.limits.maximum_tool_stderr_log_bytes,
        modelFetchTimeoutMilliseconds: configuration.tool_runtimes.python.install_timeout_seconds * 1000,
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
          agentSessions: journal,
          agentObservations: reporter,
          logger: logger.child({ component: "acp" }),
        }),
        apiKey: new ApiTurnRoute({
          configuration,
          sessions: apiSessions,
          apiKeys,
          gta,
          connectTools: connectDmwTools,
          routeStatusMayHaveChanged: (routeId) => { inBackground(reporter.refreshApiRoute(routeId), "api_route_discovery_failed"); },
        }),
      },
    });
    const turnRunner = runner;
    turnsRunning = () => turnRunner.runningTurns().length;
    // Hosted project workspaces (ADR-0022, M3-11): nothing they hold moves during a turn.
    const workspaces = new WorkspaceManager({
      dataDirectory: input.dataDirectory,
      serverUrl: input.origin,
      logger: logger.child({ component: "workspaces" }),
      turnsRunning: () => turnRunner.runningTurns().length,
    });
    const stopWorkspaces = workspaces.start();
    reporter.onChange(() => {
      const messageId = newMessageId();
      hub.send(buildConnectorMessage("capabilities.changed", { report: reporter.buildReport(messageId) }, null, messageId));
    });
    // A `capabilities probe` in another terminal, or a turn's observation, reaches the server.
    const stopWatchingFacts = reporter.watchFactStore(factStoreCheckMilliseconds);
    const stopWatchingPrograms = reporter.watchAgentPrograms(agentProgramCheckMilliseconds);
    // LLMs released while it runs reach the pickers without a refresh: idle agents probed again,
    // and GTA asked, which lists a route anew once its own recheck time passed. Half the interval
    // as the age, so a probe that ended just after one check is due at the next (Sol R1 S4).
    const stopWatchingModels = repeatWithoutOverlap(modelCheckMilliseconds, async () => {
      await reporter.observeStaleModels(modelCheckMilliseconds / 2);
      await reporter.refreshApiRoutes(false, true);
    }, () => { logger.log("warn", "model_check_failed", {}); });
    let hubState: HubConnectionState = "idle";
    hub.onStateChange((state) => {
      hubState = state;
      logger.log("info", "hub_state", { state });
      if (state === "ready" && !hub.agrees(toolRunsFeature)) logger.log("warn", "tool_runs_off", { server: input.origin, reason: "server_older_than_connector" });
    });
    hub.start({
      hello: (reportMessageId) => ({
        report: reporter.buildReport(reportMessageId),
        running_turns: turnRunner.runningTurns(),
        live_agent_sessions: sessions.liveSessionKeys(),
        pending_result_turn_ids: journal.pendingResults().map((result) => result.turn_id),
      }),
      heartbeat: () => ({
        running_turn_ids: turnRunner.runningTurns().map((turn) => turn.turn_id),
        free_turn_slots: acpSessions.free(),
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
          case "workspace.changed":
            workspaces.handleChanged(message.payload);
            return;
          case "workspace.source_moved":
            workspaces.handleSourceMoved(message.payload);
            return;
          case "capabilities.refresh":
            agentProbeInBackground(reporter.refreshModels(message.payload.agent_id), "model_refresh_failed");
            return;
          case "page.open":
            inBackground(page.openSignedIn(message.payload.section).then((outcome) => {
              logger.log("info", "page_open_requested", { section: message.payload.section, outcome });
              hub.send(buildConnectorMessage("page.opened", { outcome }, message.message_id));
            }), "page_open_failed");
            return;
          case "draft.read":
            // The agent checks or submits its step's draft (threads.md T-3b): its bytes, digest and size, never its path.
            inBackground(runBoxes.read(message.payload.turn_id, message.payload.maximum_bytes).then((outcome) => {
              logger.log("info", "draft_read", { turn_id: message.payload.turn_id, outcome: outcome.kind === "read" ? "read" : outcome.reason });
              hub.send(buildConnectorMessage("draft.read.answer", { outcome }, message.message_id));
            }), "draft_read_failed");
            return;
          case "update.install":
            // The owner's Update (F159): the tray asks the channel, verifies and installs.
            logger.log("info", "update_install_requested", { under_tray: input.tray !== undefined });
            input.tray?.installUpdate();
            return;
          case "agent_sign_in.start": {
            // The same login the page's Sign in starts (F122); the person finishes it here.
            const outcome = agentControl?.signIn(message.payload.agent_id) ?? "not_available";
            logger.log("info", "agent_sign_in_requested", { agent_id: message.payload.agent_id, outcome });
            hub.send(buildConnectorMessage("agent_sign_in.started", { outcome }, message.message_id));
            return;
          }
          case "agent_sign_out.start": {
            // Sign-out, or sign-out then the agent's own login, which the person finishes here.
            const outcome = agentControl?.signOut(message.payload) ?? "not_available";
            logger.log("info", "agent_sign_out_requested", { agent_id: message.payload.agent_id, action: message.payload.action, outcome });
            hub.send(buildConnectorMessage("agent_sign_out.started", { outcome }, message.message_id));
            return;
          }
          case "agent_program.use_tested": {
            // The PC owner's "Use the tested program" in the app (ADR-0046 D-5): the same switch as the page's.
            const outcome = agentControl?.useTestedProgram(message.payload.agent_id) ?? "not_available";
            logger.log("info", "agent_program_use_tested_requested", { agent_id: message.payload.agent_id, outcome });
            hub.send(buildConnectorMessage("agent_program.chosen", { outcome }, message.message_id));
            return;
          }
          case "tool_approval.answer": {
            // The owner answered in the web app (TA-6); the same answer the page records.
            const answer = message.payload;
            let outcome: ToolApprovalOutcome;
            try {
              outcome = answerFromWebApp(consentStore, answer, { pairedUserId: hub.pairedUserId, now: new Date() });
            } catch {
              // The consent files stayed busy: no answer, so the server says none came and the person tries again.
              // No error text in the log: a broken file's would quote it (CN-13).
              logger.log("warn", "tool_approval_relay_failed", { tool_ref: answer.tool_ref });
              return;
            }
            logger.log("info", "tool_approval_relayed", { tool_ref: answer.tool_ref, turn_id: answer.turn_id, answer: answer.answer, outcome });
            hub.send(buildConnectorMessage("tool_approval.answered", { outcome }, message.message_id));
            return;
          }
          default:
            return;
        }
      },
    });

    const stopPublishingStatus = publishStatus(input, () => ({
      server: input.origin,
      connectorId: input.pairing.connector_id,
      hub: hubState,
      turnsRunning: turnRunner.runningTurns().length,
      approvalsWaiting: consentStore.openRequests().length,
      toolRunsOff: hubState === "ready" && !hub.agrees(toolRunsFeature),
      agents: agentControl?.entries() ?? [],
      logFolder: path.join(input.dataDirectory, "logs"),
    }));
    input.tray?.attach({
      openPage: (section) => page.openSignedIn(section),
      checkAgents: () => { agentControl?.checkAgain(); },
      stopWhenIdle: () => {
        logger.log("info", "connector_stopping_when_idle", { running_turns: turnRunner.runningTurns().length });
        void turnRunner.drain().then(() => { hub.stop("shutdown"); });
      },
    });

    stopSignal.addEventListener("abort", () => { hub.stop("shutdown"); }, { once: true });
    // A stop asked for while the connector started (such as the tray's, before an update) holds too.
    if (stopSignal.aborted) hub.stop("shutdown");
    const reason = await hub.stopped();
    stopPublishingStatus();
    // Again as the end begins, whatever ended the hub: the turns and programs it now waits for.
    publishStopping();
    stopWatchingFacts();
    stopWatchingPrograms();
    stopWatchingModels();
    stopWorkspaces();
    if (reason === "authentication_refused" || reason === "revoked") recordPairingEnd(input.serverDirectory, input.pairing.connector_id, reason);
    logger.log("info", "connector_stopping", { reason, connector_id: input.pairing.connector_id });
    await turnRunner.stopAll();
    await sessions.closeAll();
    return reason;
  } finally {
    // On every path: the API routes' work below waits on GTA and ends with it.
    await gtaToStop?.stop();
    await agentControl?.stop();
    await downloads.stop();
    await approvalPage?.stop();
    // After what it waits on stopped (GTA, downloads): none of it writes once the connector has ended.
    while (background.size > 0) await Promise.allSettled(background);
    lock.release();
  }
}

/** Publishes the status to the tray whenever it changed; returns the stop. */
function publishStatus(input: ConnectorRuntimeInput, facts: () => Parameters<typeof runningStatus>[0]): () => void {
  const tray = input.tray;
  if (tray === undefined) return () => undefined;
  let last = "";
  const check = (): void => {
    try {
      const status = runningStatus(facts());
      const shown = JSON.stringify(status);
      if (shown === last) return;
      last = shown;
      tray.publish(status);
    } catch {
      input.logger.log("warn", "tray_status_failed");
    }
  };
  check();
  const timer = setInterval(check, statusCheckMilliseconds);
  return () => { clearInterval(timer); };
}
