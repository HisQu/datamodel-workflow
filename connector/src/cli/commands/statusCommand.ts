import path from "node:path";

import { probeAgent, refreshAgentModels } from "../../capabilities/agentProbe.js";
import { ApiRouteReports } from "../../capabilities/apiRouteReports.js";
import type { AgentConfiguration, ApiRouteConfiguration } from "../../config/generated/connectorConfiguration.js";
import { apiKinds } from "../../gta/gtaRoutes.js";
import { serverDataDirectory } from "../../config/paths.js";
import { parseServerOrigin } from "../../config/serverOrigin.js";
import { readLocalPairing, type LocalPairing } from "../../identity/pairingRecord.js";
import { TurnJournal } from "../../journal/turnJournal.js";
import type { ApiRouteReport } from "../../protocol/messages.js";
import { newMessageId } from "../../protocol/identifiers.js";
import { connectorVersion } from "../../config/connectorVersion.js";
import { awaitConnection, type ConnectionPending } from "../../runtime/connectionFact.js";
import { ProcessLock } from "../../runtime/processLock.js";
import { connectionSummary } from "../../runtime/runtimeStatus.js";
import { LocalFirstApiKeyResolver } from "../../secrets/apiKeyResolver.js";
import { SecretStoreUnavailableError, type SecretStore } from "../../secrets/secretStore.js";
import { createCommandContext, selectServer, UsageError, withCommandGta, type CommandContext, type CommonFlags } from "../commandContext.js";
import { printLine } from "../terminal.js";

/**
 * `dmw-connector status`: pairings, then every agent and API route as ready, not installed,
 * not logged in, missing a key or refused, each with the next step; no secrets, no
 * workspace paths. Agents get ACP `initialize` only; API routes get GTA's model listing and
 * route status (ADR-0020). With `--wait-connected <seconds>`, only whether this PC's running
 * connector says it is connected, within that time (C1-F4): the install script's last step.
 */
export async function statusCommand(flags: CommonFlags & { readonly waitConnected?: string | undefined }): Promise<number> {
  const context = createCommandContext(flags);
  if (flags.waitConnected !== undefined) return await waitConnected(context, flags, flags.waitConnected);
  const { configuration, paths } = context;
  printLine(`dmw-connector ${connectorVersion}`);
  printLine(`Configuration: ${paths.configurationFile}`);

  printLine("\nServers");
  if (configuration.servers.length === 0) printLine("  none configured");
  for (const server of configuration.servers) {
    const origin = parseServerOrigin(server.origin);
    const directory = serverDataDirectory(paths.dataDirectory, origin);
    const running = ProcessLock.holder(directory);
    const paired = pairingState(directory, origin, context.deviceKeys);
    const journal = TurnJournal.open(path.join(directory, "journal.json"));
    printLine(`  ${origin}: ${paired}` +
      `; ${running === null ? "not running" : `running (process ${running})`}` +
      `; ${journal.pendingResults().length} undelivered result(s), ${journal.unfinishedTurns().length} unfinished turn(s)`);
  }

  // Agents and API routes are checked at the same time; GTA may take a while to start.
  const apiKeys = new LocalFirstApiKeyResolver(context.apiKeys);
  const [agentLines, apiLines] = await Promise.all([
    Promise.all(
      Object.entries(configuration.agents).map(([agentId, agent]) => (agent === undefined ? Promise.resolve(null) : agentLine(context, agentId, agent))),
    ),
    withCommandGta(context, async (gta) => {
      const routes = new ApiRouteReports({ configuration, apiKeys, gta });
      await routes.discoverAll();
      const lines = routes.reports(newMessageId()).flatMap((report) => {
        const route = configuration.api_routes[report.route_id];
        return route === undefined ? [] : [apiRouteLine(report, route)];
      });
      const identity = gta.identity;
      if (identity !== null) lines.push(`  GTA ${identity.version ?? "?"} at ${identity.revision?.slice(0, 12) ?? "an unknown commit"}, environment ${identity.environment_digest.slice(0, 19)}`);
      return lines;
    }),
  ]);

  printLine("\nAgents (each opens one session and closes it, without a prompt)");
  if (Object.keys(configuration.agents).length === 0) printLine("  none configured");
  for (const line of agentLines) if (line !== null) printLine(line);

  printLine("\nAPI routes through GTA (the provider's model listing; no model is asked anything)");
  if (Object.keys(configuration.api_routes).length === 0) printLine("  none configured");
  for (const line of apiLines) printLine(line);

  printLine("\nPermission profiles");
  for (const [name, profile] of Object.entries(configuration.permission_profiles)) {
    if (profile === undefined) continue;
    printLine(`  ${name}: workspace ${profile.workspace === "" ? "(empty folder per session)" : profile.workspace}, ` +
      `read ${profile.read}, write ${profile.write}, execute ${profile.execute}, fetch ${profile.fetch}`);
  }
  printLine("\nWhat each LLM can do: dmw-connector capabilities list");
  return 0;
}

/** A server's pairing as `readLocalPairing` answers, with the next step where it doesn't count. */
function pairingState(directory: string, origin: string, deviceKeys: SecretStore): string {
  let pairing: LocalPairing;
  try {
    pairing = readLocalPairing(directory, origin, deviceKeys);
  } catch (error) {
    // Status still lists the rest: the keychain is asked only about a pairing that may count.
    if (error instanceof SecretStoreUnavailableError) return "paired, but no usable keychain to check its device key";
    throw error;
  }
  return pairingWords(pairing);
}

/** A pairing as `readLocalPairing` answers it, with the next step where it doesn't count. */
function pairingWords(pairing: LocalPairing): string {
  switch (pairing.kind) {
    case "paired":
      return `paired as ${pairing.record.connector_id}`;
    case "not_paired":
      return "not paired";
    case "ended":
      return pairing.reason === "revoked" ? "revoked; pair again" : "server no longer knows this PC; pair again";
    case "no_device_key":
      return "no device key on this PC; pair again";
    case "device_key_mismatch":
      return "this PC's device key is not the paired one; pair again";
  }
}

/**
 * `status --wait-connected <seconds>`: one line, and exit 0 connected, 1 the pairing can't connect
 * (pair again), 3 not confirmed within the time. Connected is only what the running connector
 * recorded of its own hub (runtime/connectionFact.ts), never that a process or a service runs.
 */
async function waitConnected(context: CommandContext, flags: CommonFlags, value: string): Promise<number> {
  const seconds = Number(value);
  if (!Number.isInteger(seconds) || seconds < 1 || seconds > 600) throw new UsageError("--wait-connected takes whole seconds from 1 to 600.");
  const server = selectServer(context, flags);
  const outcome = await awaitConnection({
    serverDirectory: server.directory,
    readPairing: () => readLocalPairing(server.directory, server.origin, context.deviceKeys),
    deadlineMilliseconds: seconds * 1000,
  });
  switch (outcome.kind) {
    case "connected":
      printLine(`Connected to ${server.origin} as ${outcome.connectorId}.`);
      return 0;
    case "pairing_unusable":
      printLine(`Not connected to ${server.origin}: ${pairingWords(outcome.pairing)}.`);
      return 1;
    case "not_confirmed":
      printLine(`Not connected within ${String(seconds)} s: ${pendingWords(server.origin, outcome.pending)}`);
      return 3;
  }
}

function pendingWords(origin: string, pending: ConnectionPending): string {
  if (pending === "not_running") return "the connector isn't running.";
  if (pending === "starting") return "the connector is still starting.";
  // The tray's words for the same hub state.
  const summary = connectionSummary(pending, origin);
  const label = summary.label.endsWith("…") ? summary.label : `${summary.label}.`;
  return summary.detail === null ? label : `${label} ${summary.detail}`;
}

async function agentLine(context: CommandContext, agentId: string, agent: AgentConfiguration): Promise<string> {
  const options = {
    dataDirectory: context.paths.dataDirectory,
    connectorVersion,
    initializeTimeoutMilliseconds: context.configuration.limits.agent_initialize_timeout_seconds * 1000,
  };
  const probe = await probeAgent(agentId, agent, options);
  const name = `  ${agentId} (${agent.profile} profile)`;
  switch (probe.kind) {
    case "initialized": {
      // `initialize` answers for an expired login too (CW-2): the session "Check again" opens tells.
      const session = await refreshAgentModels(agentId, agent, options);
      if (session.kind === "not_logged_in") return `${name}: not signed in. Sign in: ${agent.login_hint ?? `dmw-connector agents login ${agentId}`}`;
      if (session.kind === "failed") return `${name}: not working: ${session.detail}.`;
      const login = agent.login_hint === undefined ? "" : ` It uses your login; if a turn asks for one: ${agent.login_hint}`;
      return `${name}: ready: ${probe.agentInfo?.name ?? "unnamed agent"} ${probe.agentInfo?.version ?? ""}, MCP over ${probe.mcpTransports.http ? "HTTP" : "stdio"}.${login}`;
    }
    case "not_installed":
      return `${name}: not installed: ${probe.detail}.${agent.install_hint === undefined ? "" : ` Next: ${agent.install_hint}`}`;
    case "failed":
      return `${name}: not working: ${probe.detail}.${agent.login_hint === undefined ? "" : ` If it needs a login: ${agent.login_hint}`}`;
  }
}

function apiRouteLine(report: ApiRouteReport, route: ApiRouteConfiguration): string {
  const name = `  ${report.route_id} (${report.base_url_host}, ${apiKinds[route.api].api})`;
  if (!report.key_present) return `${name}: missing key. Next: ${keyHintOf(route)}`;
  if (report.problem?.code === "provider_authentication_failed") {
    return `${name}: key refused: ${report.problem.detail} Next: check the key, then ${keyHintOf(route)}`;
  }
  if (report.status !== "ready") return `${name}: not working: ${report.problem?.detail ?? "unknown problem"}`;
  const listed = report.models_source === "provider_list" ? "listed by the provider" : "configured";
  const state = report.provider_status == null ? "" : `, status ${report.provider_status.state}`;
  return `${name}: ready, ${report.models.length} model(s) ${listed}${state}.`;
}

/** How to store a route's key: the configured hint, or the connector's own command. */
export function keyHintOf(route: Pick<ApiRouteConfiguration, "key" | "key_hint">): string {
  return route.key_hint ?? `dmw-connector keys set ${route.key}`;
}
