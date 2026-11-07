import type { LoadSessionRequest, McpServer, SessionConfigOption, SessionConfigSelectOption } from "@agentclientprotocol/sdk";

import { removeEnvironmentValue } from "../../childProcess/environment.js";
import { neverAskingModeOf } from "../../config/agentCatalogue.js";
import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { Logger } from "../../logging/logger.js";
import type { AgentReport, AgentSetupRecord, McpAccess, OfferedModel, TurnStart } from "../../protocol/messages.js";
import type { SecretStore } from "../../secrets/secretStore.js";
import { prepareWorkingFolder, releaseWorkingFolder } from "../../workspaces/workingFolders.js";
import { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";
import { AcpAgentConnection, type ReopenedSession } from "./acpAgentConnection.js";
import type { AcpLiveSession } from "./acpSessionRegistry.js";
import { adapterLaunch, claudeAdapter, claudeAutoMemoryOffVariable } from "./adapterLaunch.js";
import type { AgentTarget } from "./agentTarget.js";
import { claudeMemoryUse, claudeSessionMeta } from "./claudeSessionOptions.js";
import { codexAdapter, codexConfigVariable, codexSessionConfig } from "./codexSessionConfig.js";
import type { PersonalSetupRefusal } from "./personalLayer/personalLayerFiles.js";
import { agentSetupRecord, inspectPersonalLayer, personalSetupRefusal, switchedOff } from "./personalLayer/personalLayerInspector.js";
import { writeSessionInstructions } from "./sessionInstructions.js";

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
  readonly logger: Logger;
  /** Whether the server can record that a turn may save to the agent's own memory (`personal_memory_write/1`). */
  readonly recordsPersonalMemoryWrite: () => boolean;
}

/**
 * The turn is not started with the personal setup DMW found, because the harness can't hold it to
 * the turn (`PersonalSetupRefusal`); `agentSetup` is what the turn would have run with, so its record
 * offers the person what to change, or DMW only.
 */
export class PersonalSetupRefusedError extends Error {
  constructor(
    readonly refusal: PersonalSetupRefusal,
    readonly agentSetup: AgentSetupRecord,
  ) {
    super(`The agent's own setup can't be held to this turn (${refusal.kind}: ${refusal.servers.join(", ")}).`);
  }
}

/** The agent offers no way to reopen its session, or refused to reopen this one. */
export class SessionNotReopenedError extends Error {}

/** ACP error code for "authentication required". */
const authenticationRequiredCode = -32000;

export function isAuthenticationRequired(error: unknown): boolean {
  return (error as { code?: unknown } | null)?.code === authenticationRequiredCode;
}

/**
 * Starts one adapter process and opens one session in it (CN-5 step 3): the turn's agent
 * setup (agent-profiles.md AP-1: the user's setup plus DMW, or DMW only), no client file
 * system or terminal, the profile's workspace or a new empty folder with DMW's
 * instructions, DMW's MCP server with the Thread-scoped token, and the allowed skill
 * servers. The user's unticked servers and plugins and the agent's own memory writing are
 * switched off (AP-4, AP-5); the setup is recorded by names and digests (AP-3).
 *
 * `reopen`: the agent's own ID of an earlier session to continue (a `resume` turn, F105),
 * in the same working folder, through `session/resume` or `session/load` as the agent
 * offers; `SessionNotReopenedError` when it offers neither or refuses.
 *
 * `target` is the agent in the turn's setup, as every start of the agent resolves it
 * (`agentTarget.ts`); `accountScope` the login it runs on and that login's generation, which the
 * session keeps, so it is not continued once that login changed (C1-P1).
 */
export async function openAcpSession(
  turn: TurnStart,
  target: AgentTarget,
  accountScope: AcpLiveSession["accountScope"],
  dependencies: AcpSessionOpenerDependencies,
  reopen: string | null = null,
): Promise<AcpLiveSession> {
  const { configuration } = dependencies;
  const { agentId, setup } = target;
  const agent = configuration.agents[agentId];
  const profile = configuration.permission_profiles[turn.permission_profile];
  if (agent === undefined || profile === undefined || turn.mcp === null) {
    throw new Error("Turn admission let through a turn without agent, profile or MCP access.");
  }

  const workingFolder = await prepareWorkingFolder(profile, configuration, dependencies.dataDirectory, turn.thread_id, agentId);
  let connection: AcpAgentConnection | null = null;
  try {
    const environment = { ...target.environment };
    // The one decision on Claude Code's own memory (AP-4): the environment starts with it off.
    const claudeMemory = agent.adapter === claudeAdapter ? claudeMemoryUse(agent, setup, dependencies.recordsPersonalMemoryWrite()) : "off";
    if (claudeMemory === "on") removeEnvironmentValue(environment, claudeAutoMemoryOffVariable);
    if (claudeMemory === "off_server_cannot_record") {
      dependencies.logger.log("info", "personal_memory_kept_off", { agent_id: agentId, reason: "server_cannot_record_memory_write" });
    }
    // The dedicated folder can hold servers too (OB-3a copied them there), so it is read
    // for switching them off; only `extend` records the personal layer.
    const personal = inspectPersonalLayer(agent, environment, undefined, claudeMemory);
    const sessionServerNames = [dmwServerName, ...turn.tools.skill_servers];
    const refusal = personalSetupRefusal(agentId, agent, personal, setup, sessionServerNames);
    if (refusal !== null) throw new PersonalSetupRefusedError(refusal, agentSetupRecord(setup, setup === "extend" ? (personal?.record ?? null) : null, null));
    const off = switchedOff(personal, setup);
    if (agent.adapter === codexAdapter) environment[codexConfigVariable] = JSON.stringify(codexSessionConfig(profile));
    const instructionsDigest = writeSessionInstructions(agent.adapter, workingFolder);
    connection = await AcpAgentConnection.start(
      adapterLaunch(target.launchCommand, workingFolder.path, environment),
      configuration.limits.agent_initialize_timeout_seconds * 1000,
      dependencies.connectorVersion,
    );
    const mcpServers = [
      dmwMcpServer(turn.mcp, connection.supportsHttpMcp, dependencies.mcpBridge),
      ...skillMcpServers(turn.tools.skill_servers, configuration, dependencies.skillServerKeys),
    ];
    const meta = agent.adapter === claudeAdapter ? { _meta: { ...claudeSessionMeta(agent, setup, off, mcpServers.map((server) => server.name), claudeMemory) } } : {};
    const created = reopen === null ? await connection.newSession({ cwd: workingFolder.path, mcpServers, ...meta }) : await reopened(connection, { sessionId: reopen, cwd: workingFolder.path, mcpServers, ...meta });
    const opened = connection;
    return {
      key: turn.agent_session.key,
      agentId,
      accountScope,
      profileName: turn.permission_profile,
      agentSetup: agentSetupRecord(setup, setup === "extend" ? (personal?.record ?? null) : null, instructionsDigest),
      skillServers: [...turn.tools.skill_servers],
      connection,
      acpSessionId: created.sessionId,
      workingFolder,
      workspace: new WorkspaceBoundary(workingFolder.path),
      get configOptions() {
        return opened.configOptionsOf(created.sessionId);
      },
      modes: created.modes ?? null,
      neverAskingMode: neverAskingModeOf(agent),
      cumulativeCost: undefined,
      busy: false,
    };
  } catch (error) {
    await connection?.terminate();
    await releaseWorkingFolder(workingFolder);
    throw error;
  }
}

async function reopened(connection: AcpAgentConnection, request: LoadSessionRequest): Promise<{ sessionId: string } & ReopenedSession> {
  const reopening = connection.sessionReopening;
  if (reopening === null) throw new SessionNotReopenedError("The agent offers neither session/resume nor session/load.");
  try {
    return { sessionId: request.sessionId, ...(await connection.reopenSession(request, reopening)) };
  } catch (error) {
    if (isAuthenticationRequired(error)) throw error;
    throw new SessionNotReopenedError(`The agent did not reopen its session (session/${reopening}).`);
  }
}

/** The name DMW's own MCP server has in every session (CN-7). */
const dmwServerName = "dmw";

export function dmwMcpServer(access: McpAccess, agentSupportsHttp: boolean, bridge: McpBridgeCommand): McpServer {
  if (agentSupportsHttp) {
    return { type: "http", name: dmwServerName, url: access.url, headers: [{ name: "Authorization", value: `Bearer ${access.token}` }] };
  }
  return {
    name: dmwServerName,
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

/**
 * The model the session has selected now, as the agent states it in its config options:
 * its own ID, never one DMW guesses (an alias stays the agent's). `null` without one.
 */
export function currentModelIdOf(options: readonly SessionConfigOption[]): string | null {
  const value = modelConfigOption(options)?.currentValue;
  return typeof value === "string" && value !== "" ? value : null;
}

export function selectOptionsOf(option: SessionConfigOption & { type: "select" }): SessionConfigSelectOption[] {
  return option.options.flatMap((entry) => ("options" in entry ? entry.options : [entry]));
}

export function offeredModelsOf(options: readonly SessionConfigOption[]): OfferedModel[] {
  const option = modelConfigOption(options);
  if (option === undefined) return [];
  return selectOptionsOf(option).map((choice) => ({ model_id: choice.value, display_name: choice.name }));
}

/** The reasoning choices for the selected model, as the agent offers them (F106). */
export function thoughtLevelConfigOption(options: readonly SessionConfigOption[]): (SessionConfigOption & { type: "select" }) | undefined {
  return options.find((option): option is SessionConfigOption & { type: "select" } => option.category === "thought_level" && option.type === "select");
}

export function offeredReasoningEffortsOf(options: readonly SessionConfigOption[]): NonNullable<AgentReport["reasoning_efforts"]> {
  const option = thoughtLevelConfigOption(options);
  return option === undefined ? [] : selectOptionsOf(option).map((choice) => ({ effort_id: choice.value, display_name: choice.name }));
}

/** One of the agent's permission modes, as the agent names and describes it (TA-3). */
export interface PermissionMode {
  readonly value: string;
  readonly name: string;
  readonly description: string | null;
}

/** The agent's permission mode choice, if it offers one as a session config option (ACP category `mode`). */
export function modeConfigOption(options: readonly SessionConfigOption[]): (SessionConfigOption & { type: "select" }) | undefined {
  return options.find((option): option is SessionConfigOption & { type: "select" } => option.category === "mode" && option.type === "select");
}

/** The mode the session is in now, as the agent states it, also after the agent changed it itself; `null` without one. */
export function currentModeOf(options: readonly SessionConfigOption[]): string | null {
  const value = modeConfigOption(options)?.currentValue;
  return typeof value === "string" && value !== "" ? value : null;
}

export function offeredPermissionModesOf(options: readonly SessionConfigOption[]): PermissionMode[] {
  const option = modeConfigOption(options);
  if (option === undefined) return [];
  return selectOptionsOf(option).map((choice) => ({ value: choice.value, name: choice.name, description: choice.description ?? null }));
}
