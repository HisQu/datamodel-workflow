import path from "node:path";

import { probeAgent } from "../../capabilities/agentProbe.js";
import { serverDataDirectory } from "../../config/paths.js";
import { parseServerOrigin } from "../../config/serverOrigin.js";
import { readPairingRecord } from "../../identity/pairingRecord.js";
import { TurnJournal } from "../../journal/turnJournal.js";
import { connectorVersion } from "../../runtime/connectorVersion.js";
import { ProcessLock } from "../../runtime/processLock.js";
import { createCommandContext, type CommonFlags } from "../commandContext.js";
import { printLine } from "../terminal.js";

/** `dmw-connector status`: pairings, agents, API routes and the journal; no secrets, no paths of workspaces. */
export async function statusCommand(flags: CommonFlags): Promise<number> {
  const context = createCommandContext(flags);
  const { configuration, paths } = context;
  printLine(`dmw-connector ${connectorVersion}`);
  printLine(`Configuration: ${paths.configurationFile}`);

  printLine("\nServers");
  if (configuration.servers.length === 0) printLine("  none configured");
  for (const server of configuration.servers) {
    const origin = parseServerOrigin(server.origin);
    const directory = serverDataDirectory(paths.dataDirectory, origin);
    const pairing = readPairingRecord(directory);
    const running = ProcessLock.holder(directory);
    const journal = TurnJournal.open(path.join(directory, "journal.json"));
    printLine(`  ${origin}: ${pairing === null ? "not paired" : `paired as ${pairing.connector_id}`}` +
      `; ${running === null ? "not running" : `running (process ${running})`}` +
      `; ${journal.pendingResults().length} undelivered result(s), ${journal.unfinishedTurns().length} unfinished turn(s)`);
  }

  printLine("\nAgents (ACP initialize only; no session is opened)");
  if (Object.keys(configuration.agents).length === 0) printLine("  none configured");
  for (const [agentId, agent] of Object.entries(configuration.agents)) {
    if (agent === undefined) continue;
    const probe = await probeAgent(agentId, agent, {
      dataDirectory: paths.dataDirectory,
      connectorVersion,
      initializeTimeoutMilliseconds: configuration.limits.agent_initialize_timeout_seconds * 1000,
    });
    const description =
      probe.kind === "initialized"
        ? `ready: ${probe.agentInfo?.name ?? "unnamed agent"} ${probe.agentInfo?.version ?? ""}, MCP over ${probe.mcpTransports.http ? "HTTP" : "stdio"}`
        : `${probe.kind.replace("_", " ")}: ${probe.detail}`;
    printLine(`  ${agentId} (${agent.profile} profile): ${description}`);
  }

  printLine("\nAPI routes");
  if (Object.keys(configuration.api_routes).length === 0) printLine("  none configured");
  const keyNames = new Set(context.apiKeys.listAccounts());
  for (const [routeId, route] of Object.entries(configuration.api_routes)) {
    if (route === undefined) continue;
    printLine(`  ${routeId}: ${new URL(route.base_url).host}, key ${route.key} ${keyNames.has(route.key) ? "present" : "missing"}`);
  }

  printLine("\nPermission profiles");
  for (const [name, profile] of Object.entries(configuration.permission_profiles)) {
    if (profile === undefined) continue;
    printLine(`  ${name}: workspace ${profile.workspace === "" ? "(empty folder per session)" : profile.workspace}, ` +
      `read ${profile.read}, write ${profile.write}, execute ${profile.execute}, fetch ${profile.fetch}`);
  }
  return 0;
}
