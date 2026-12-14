import type { LoadSessionRequest, McpServer, SessionConfigOption, SessionConfigSelectOption } from "@agentclientprotocol/sdk";

import { permissionModesOf } from "./permissionModes.js";
import type { PermissionProfileConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { ConnectorConfiguration } from "../../config/loadConfiguration.js";
import type { AgentReport, AgentSetupRecord, McpAccess, OfferedModel, TurnStart } from "../../protocol/messages.js";
import type { SecretStore } from "../../secrets/secretStore.js";
import { boxProtectedPaths } from "../../workspaces/boxAccess.js";
import type { OpenedBox } from "../../workspaces/runBoxes.js";
import { prepareWorkingFolder, releaseWorkingFolder } from "../../workspaces/workingFolders.js";
import { WorkspaceBoundary } from "../../workspaces/workspaceBoundary.js";
import { AcpAgentConnection, AgentAnswerTimeoutError, AgentProgramNotStartedError, type AnswerLimit, type ReopenedSession } from "./acpAgentConnection.js";
import type { AcpLiveSession } from "./acpSessionRegistry.js";
import type { SessionOpenStage } from "../../protocol/problems.js";
import { adapterEnvironment, adapterLaunch, claudeAdapter, effectiveAgentSetup, resolveAdapter } from "./adapterLaunch.js";
import { claudeSessionMeta } from "./claudeSessionOptions.js";
import { commandsAllowed, commandsSandboxed } from "./commandSandbox.js";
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
}

export class AgentNotInstalledError extends Error {}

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
    super(`The agent's own setup can't be held to this turn (${refusal.kind}).`);
  }
}

/** The agent offers no way to reopen its session, or refused to reopen this one. */
export class SessionNotReopenedError extends Error {}

/** The agent's program stopped the session's opening at `stage`; `failure` is its error or the connection's. */
export class SessionOpenFailedError extends Error {
  constructor(
    readonly stage: SessionOpenStage,
    readonly failure: unknown,
  ) {
    super(`The agent's session did not open (${stage}).`);
  }
}

/** ACP error code for "authentication required". */
const authenticationRequiredCode = -32000;

/** The ACP calls whose answers say something of the agent's login (connector.md TA-5b). */
export type AcpCall = "initialize" | "session/new" | "session/load" | "session/resume" | "session/prompt";

/**
 * ACP's `auth_required` from one call of opening a session, naming that call, so the account
 * state can judge it (TA-5b: `initialize` proves nothing). It keeps ACP's code, so it is
 * still a login request wherever that is checked.
 */
export class LoginRefusedError extends Error {
  readonly code = authenticationRequiredCode;

  constructor(readonly call: AcpCall, options?: ErrorOptions) {
    super(`The agent asked for a login at ${call}.`, options);
  }
}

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
 * Each request that opens the session is bounded (`agent_initialize_timeout_seconds`,
 * `agent_session_open_timeout_seconds`), and `stopSignal`, the turn's Stop, ends the wait at
 * once; either way the adapter's process tree is stopped.
 */
export async function openAcpSession(turn: TurnStart, agentId: string, dependencies: AcpSessionOpenerDependencies, reopen: string | null = null, stopSignal?: AbortSignal, box: Pick<OpenedBox, "readOnly" | "skills"> = { readOnly: [], skills: [] }): Promise<AcpLiveSession> {
  const { configuration } = dependencies;
  const agent = configuration.agents[agentId];
  const profile = configuration.permission_profiles[turn.permission_profile];
  if (agent === undefined || profile === undefined || turn.mcp === null) {
    throw new Error("Turn admission let through a turn without agent, profile or MCP access.");
  }
  const adapter = resolveAdapter(agent, dependencies.dataDirectory);
  if (adapter.kind === "not_installed") throw new AgentNotInstalledError(adapter.reason);

  const workingFolder = prepareWorkingFolder(profile, configuration, dependencies.dataDirectory, turn.thread_id, agentId);
  const sandboxed = commandsSandboxed(agent);
  const runsPrograms = commandsAllowed(profile, sandboxed);
  // Programs the harness's sandbox confines: their writes stay in the box (T-3c), out of its protected paths.
  const confinedPrograms = runsPrograms && profile.execute === "sandboxed";
  let connection: AcpAgentConnection | null = null;
  try {
    const setup = effectiveAgentSetup(agent, turn.agent_setup);
    const environment = adapterEnvironment(agentId, agent, dependencies.dataDirectory, setup);
    // The dedicated folder can hold servers too (OB-3a copied them there), so it is read
    // for switching them off; only `extend` records the personal layer.
    const personal = inspectPersonalLayer(agent, environment);
    const refusal = personalSetupRefusal(agentId, agent, personal, setup);
    if (refusal !== null) throw new PersonalSetupRefusedError(refusal, agentSetupRecord(setup, setup === "extend" ? (personal?.record ?? null) : null, null));
    const off = switchedOff(personal, setup);
    if (agent.adapter === codexAdapter) environment[codexConfigVariable] = JSON.stringify(codexSessionConfig(profile, off.servers, runsPrograms));
    const instructionsDigest = writeSessionInstructions(agent.adapter, workingFolder);
    connection = await atStage("initialize", AcpAgentConnection.start(
      adapterLaunch(adapter.launchCommand, workingFolder.path, environment),
      configuration.limits.agent_initialize_timeout_seconds * 1000,
      dependencies.connectorVersion,
      { stopSignal },
    ));
    const opening: AnswerLimit = { milliseconds: configuration.limits.agent_session_open_timeout_seconds * 1000, stopSignal };
    const mcpServers = [
      dmwMcpServer(turn.mcp, connection.supportsHttpMcp, dependencies.mcpBridge),
      ...skillMcpServers(turn.tools.skill_servers, configuration, dependencies.skillServerKeys),
    ];
    const meta = agent.adapter === claudeAdapter ? { _meta: { ...claudeSessionMeta(agent, setup, off.plugins, mcpServers.map((server) => server.name), workingFolder.memoryRedirect, confinedPrograms ? commandWriteDenials(workingFolder.path, box.readOnly, workingFolder.namedFolder) : null) } } : {};
    const additionalDirectories = addedFolders(agent.adapter, profile, workingFolder.namedFolder, confinedPrograms);
    const created = reopen === null ? await atStage("session_new", connection.newSession({ cwd: workingFolder.path, additionalDirectories, mcpServers, ...meta }, opening)) : await reopened(connection, { sessionId: reopen, cwd: workingFolder.path, additionalDirectories, mcpServers, ...meta }, opening);
    const opened = connection;
    return {
      key: turn.agent_session.key,
      threadId: turn.thread_id,
      agentId,
      profileName: turn.permission_profile,
      agentSetup: agentSetupRecord(setup, setup === "extend" ? (personal?.record ?? null) : null, instructionsDigest, box.skills),
      skillServers: [...turn.tools.skill_servers],
      connection,
      acpSessionId: created.sessionId,
      workingFolder,
      workspace: new WorkspaceBoundary(workingFolder.path),
      namedFolder: workingFolder.namedFolder === null ? null : new WorkspaceBoundary(workingFolder.namedFolder),
      commandsSandboxed: sandboxed,
      get configOptions() {
        return opened.configOptionsOf(created.sessionId);
      },
      modes: created.modes ?? null,
      permissionModes: permissionModesOf(agent),
      cumulativeCost: undefined,
      busy: false,
    };
  } catch (error) {
    await connection?.terminate();
    await releaseWorkingFolder(workingFolder);
    throw error;
  }
}

/**
 * The profile's workspace as a folder added beside the box (ACP `additionalDirectories`, which
 * both pinned adapters take; threads.md T-3c). Claude Code then reads it with its own tools,
 * and asks before each edit; Codex makes every added folder writable for its commands, so it
 * gets one only when the profile allows writing.
 */
/**
 * The profile's own folder beside the box, as ACP `additionalDirectories`. For Codex it is a
 * writable root of its sandbox, so it is added only for writing, and never while its programs
 * run confined: their writes stay in the box. Claude's sandbox is told to deny it instead.
 */
function addedFolders(adapter: string | undefined, profile: PermissionProfileConfiguration, namedFolder: string | null, confinedPrograms: boolean): string[] {
  if (namedFolder === null) return [];
  const opened = adapter === codexAdapter ? profile.write === "allow" && !confinedPrograms : profile.read === "allow" || profile.write === "allow";
  return opened ? [namedFolder] : [];
}

/** Where Claude's sandboxed commands may not write: the box's protected paths, and the profile's own folder. */
function commandWriteDenials(boxFolder: string, readOnly: readonly string[], namedFolder: string | null): string[] {
  return [...boxProtectedPaths({ folder: boxFolder, readOnly }), ...(namedFolder === null ? [] : [namedFolder])];
}

/** Marks where the opening stopped; a login request names its call, for the route's own answer. */
async function atStage<T>(stage: "initialize" | "session_new", step: Promise<T>): Promise<T> {
  try {
    return await step;
  } catch (error) {
    if (isAuthenticationRequired(error)) throw new LoginRefusedError(stage === "initialize" ? "initialize" : "session/new", { cause: error });
    throw new SessionOpenFailedError(error instanceof AgentProgramNotStartedError ? "program_start" : stage, error);
  }
}

async function reopened(connection: AcpAgentConnection, request: LoadSessionRequest, limit: AnswerLimit): Promise<{ sessionId: string } & ReopenedSession> {
  const reopening = connection.sessionReopening;
  if (reopening === null) throw new SessionNotReopenedError("The agent offers neither session/resume nor session/load.");
  try {
    return { sessionId: request.sessionId, ...(await connection.reopenSession(request, reopening, limit)) };
  } catch (error) {
    if (isAuthenticationRequired(error)) throw new LoginRefusedError(`session/${reopening}`, { cause: error });
    const why = error instanceof AgentAnswerTimeoutError ? ": it did not answer in time" : "";
    throw new SessionNotReopenedError(`The agent did not reopen its session (session/${reopening})${why}.`);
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

/** The reasoning effort the session has selected now, as the agent states it; `null` without one. */
export function currentReasoningEffortOf(options: readonly SessionConfigOption[]): string | null {
  const value = thoughtLevelConfigOption(options)?.currentValue;
  return typeof value === "string" && value !== "" ? value : null;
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
