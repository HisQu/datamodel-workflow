import type { McpServer, SessionConfigOption, SessionConfigSelectOption } from "@agentclientprotocol/sdk";

import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { McpAccess, OfferedModel, TurnStart } from "../../protocol/messages.js";
import type { SecretStore } from "../../secrets/secretStore.js";
import { prepareWorkingFolder, releaseWorkingFolder } from "../../workspaces/workingFolders.js";
import { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";
import { AcpAgentConnection } from "./acpAgentConnection.js";
import type { AcpLiveSession } from "./acpSessionRegistry.js";
import { adapterEnvironment, adapterLaunch, resolveAdapter } from "./adapterLaunch.js";
import { codexAdapter, codexConfigVariable, codexSessionConfig } from "./codexSessionConfig.js";

/** How the agent reaches the stdio bridge to DMW's MCP endpoint (CN-7). */
export interface McpBridgeCommand {
  readonly command: string;
  readonly args: readonly string[];
}

export interface AcpSessionOpenerDependencies {
  readonly configuration: ConnectorConfiguration;
  readonly dataDirectory: string;
  readonly connectorVersion: string;
  readonly mcpBridge: McpBridgeCommand;
  readonly skillServerKeys: SecretStore;
}

export class AgentNotInstalledError extends Error {}

/** ACP error code for "authentication required". */
const authenticationRequiredCode = -32000;

export function isAuthenticationRequired(error: unknown): boolean {
  return (error as { code?: unknown } | null)?.code === authenticationRequiredCode;
}

/**
 * Starts one adapter process and opens one session in it (CN-5 step 3): the dedicated
 * profile, no client file system or terminal, the profile's workspace or a new empty
 * folder, DMW's MCP server with the Thread-scoped token, and the allowed skill servers.
 */
export async function openAcpSession(turn: TurnStart, agentId: string, dependencies: AcpSessionOpenerDependencies): Promise<AcpLiveSession> {
  const { configuration } = dependencies;
  const agent = configuration.agents[agentId];
  const profile = configuration.permission_profiles[turn.permission_profile];
  if (agent === undefined || profile === undefined || turn.mcp === null) {
    throw new Error("Turn admission let through a turn without agent, profile or MCP access.");
  }
  const adapter = resolveAdapter(agent);
  if (adapter.kind === "not_installed") throw new AgentNotInstalledError(adapter.reason);

  const workingFolder = prepareWorkingFolder(profile, configuration, dependencies.dataDirectory);
  let connection: AcpAgentConnection | null = null;
  try {
    const environment = adapterEnvironment(agentId, agent, dependencies.dataDirectory);
    if (agent.adapter === codexAdapter) environment[codexConfigVariable] = JSON.stringify(codexSessionConfig(profile));
    connection = await AcpAgentConnection.start(
      adapterLaunch(adapter.launchCommand, workingFolder.path, environment),
      configuration.limits.agent_initialize_timeout_seconds * 1000,
      dependencies.connectorVersion,
    );
    const mcpServers = [
      dmwMcpServer(turn.mcp, connection.supportsHttpMcp, dependencies.mcpBridge),
      ...skillMcpServers(turn.tools.skill_servers, configuration, dependencies.skillServerKeys),
    ];
    const created = await connection.newSession({ cwd: workingFolder.path, mcpServers });
    return {
      key: turn.agent_session.key,
      agentId,
      profileName: turn.permission_profile,
      skillServers: [...turn.tools.skill_servers],
      connection,
      acpSessionId: created.sessionId,
      workingFolder,
      workspace: new WorkspaceBoundary(workingFolder.path),
      configOptions: created.configOptions ?? [],
      modes: created.modes ?? null,
      cumulativeCost: undefined,
      busy: false,
    };
  } catch (error) {
    await connection?.terminate();
    await releaseWorkingFolder(workingFolder);
    throw error;
  }
}

export function dmwMcpServer(access: McpAccess, agentSupportsHttp: boolean, bridge: McpBridgeCommand): McpServer {
  if (agentSupportsHttp) {
    return { type: "http", name: "dmw", url: access.url, headers: [{ name: "Authorization", value: `Bearer ${access.token}` }] };
  }
  return {
    name: "dmw",
    command: bridge.command,
    args: [...bridge.args],
    env: [
      { name: "DMW_MCP_URL", value: access.url },
      { name: "DMW_MCP_TOKEN", value: access.token },
    ],
  };
}

function skillMcpServers(names: readonly string[], configuration: ConnectorConfiguration, keys: SecretStore): McpServer[] {
  return names.flatMap((name): McpServer[] => {
    const server = configuration.skill_servers[name];
    if (server === undefined) return [];
    if (server.command !== undefined) {
      const [command, ...args] = server.command;
      return [{ name, command, args, env: [] }];
    }
    const key = server.key === undefined ? null : keys.read(server.key);
    const headers = key === null ? [] : [{ name: "Authorization", value: `Bearer ${key}` }];
    return [{ type: "http", name, url: server.url ?? "", headers }];
  });
}

/** The agent's model choice, if it offers one as a session config option (CN-4). */
export function modelConfigOption(options: readonly SessionConfigOption[]): (SessionConfigOption & { type: "select" }) | undefined {
  return options.find((option): option is SessionConfigOption & { type: "select" } => option.category === "model" && option.type === "select");
}

export function selectOptionsOf(option: SessionConfigOption & { type: "select" }): SessionConfigSelectOption[] {
  return option.options.flatMap((entry) => ("options" in entry ? entry.options : [entry]));
}

export function offeredModelsOf(options: readonly SessionConfigOption[]): OfferedModel[] {
  const option = modelConfigOption(options);
  if (option === undefined) return [];
  return selectOptionsOf(option).map((choice) => ({ model_id: choice.value, display_name: choice.name }));
}
