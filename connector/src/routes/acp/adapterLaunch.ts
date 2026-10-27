import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import type { AgentSetupKind } from "../../protocol/messages.js";
import { resolveCommand } from "../../childProcess/commandResolution.js";
import { childEnvironment, setEnvironmentValue } from "../../childProcess/environment.js";
import type { ProcessLaunch } from "../../childProcess/processTree.js";

export const claudeAdapter = "@agentclientprotocol/claude-agent-acp";
export const codexAdapter = "@agentclientprotocol/codex-acp";

/** The configuration folder variable of the pinned adapters (CN-3, Q-46). */
const knownProfileVariables: Readonly<Record<string, string>> = {
  [claudeAdapter]: "CLAUDE_CONFIG_DIR",
  [codexAdapter]: "CODEX_HOME",
};

/**
 * Each pinned adapter's own variables: its configuration folder and where its program is.
 * claude-agent-acp runs the Claude Agent SDK's `claude`, which keeps its login in
 * `CLAUDE_CONFIG_DIR` (on macOS in the keychain) and needs Git Bash on Windows;
 * codex-acp runs `codex`, which keeps its login in `CODEX_HOME`.
 */
const passedToAdapter: Readonly<Record<string, readonly string[]>> = {
  [claudeAdapter]: ["CLAUDE_CONFIG_DIR", "CLAUDE_CODE_EXECUTABLE", "CLAUDE_CODE_GIT_BASH_PATH"],
  [codexAdapter]: ["CODEX_HOME", "CODEX_PATH", "CODEX_CA_CERTIFICATE"],
};

/** Claude Code's switch for its auto memory, which reads and writes alike (agent-profiles.md AP-4). */
export const claudeAutoMemoryOffVariable = "CLAUDE_CODE_DISABLE_AUTO_MEMORY";

export interface AdapterPackage {
  readonly name: string;
  readonly version: string | null;
  readonly binPath: string;
}

export type AdapterResolution =
  | { readonly kind: "resolved"; readonly launchCommand: readonly string[]; readonly adapter: { readonly package: string; readonly version: string | null } }
  | { readonly kind: "not_installed"; readonly reason: string };

const requireFromConnector = createRequire(import.meta.url);

/** Finds a pinned adapter package's executable; it runs with the connector's own Node. */
export function resolveAdapterPackage(packageName: string): AdapterPackage | null {
  let manifestPath: string;
  try {
    manifestPath = requireFromConnector.resolve(`${packageName}/package.json`);
  } catch {
    return null;
  }
  const manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8")) as { version?: string; bin?: string | Record<string, string> };
  const bin = typeof manifest.bin === "string" ? manifest.bin : Object.values(manifest.bin ?? {})[0];
  if (bin === undefined) return null;
  return { name: packageName, version: manifest.version ?? null, binPath: path.resolve(path.dirname(manifestPath), bin) };
}

export function resolveAdapter(agent: AgentConfiguration): AdapterResolution {
  if (agent.command !== undefined) {
    const found = resolveCommand(agent.command);
    if (found.kind === "not_found") return { kind: "not_installed", reason: found.reason };
    return { kind: "resolved", launchCommand: agent.command, adapter: { package: agent.command[0], version: null } };
  }
  const packageName = agent.adapter ?? "";
  const adapterPackage = resolveAdapterPackage(packageName);
  if (adapterPackage === null) return { kind: "not_installed", reason: `adapter package ${packageName} is not installed` };
  return {
    kind: "resolved",
    launchCommand: [process.execPath, adapterPackage.binPath],
    adapter: { package: adapterPackage.name, version: adapterPackage.version },
  };
}

export function agentProfileDirectory(dataDirectory: string, agentId: string): string {
  return path.join(dataDirectory, "agent-profiles", agentId);
}

export class AgentProfileError extends Error {}

/**
 * The setup a turn runs with (agent-profiles.md AP-1, AP-6): `extend` only for an agent
 * configured with the user's profile and a turn that does not require DMW only.
 */
export function effectiveAgentSetup(agent: AgentConfiguration, requested: AgentSetupKind = "extend"): AgentSetupKind {
  return agent.profile === "user" && requested === "extend" ? "extend" : "dmw_only";
}

/** The agent's configuration folder variable, if DMW knows it. */
export function profileVariableOf(agent: AgentConfiguration): string | undefined {
  return agent.profile_environment_variable ?? knownProfileVariables[agent.adapter ?? ""];
}

/**
 * The environment an adapter starts with: the `agent` allow-list of the connector's (never a
 * key, security review M-6), plus the adapter's own variables, its profile variable and the
 * configured `env_passthrough`. `dmw_only` points the agent's own configuration folder at
 * the connector's data folder, so the user's MCP servers, hooks and settings are not loaded
 * (CN-3); `extend` keeps the user's folder and adds DMW's layer (AP-2). Claude Code's auto
 * memory is off in both unless the user opted in to it for `extend` (AP-4); it is set after
 * `env`, so configuration cannot turn it back on.
 */
export function adapterEnvironment(
  agentId: string,
  agent: AgentConfiguration,
  dataDirectory: string,
  requestedSetup: AgentSetupKind = "extend",
  connectorEnvironment?: NodeJS.ProcessEnv,
): NodeJS.ProcessEnv {
  const setup = effectiveAgentSetup(agent, requestedSetup);
  const variable = profileVariableOf(agent);
  const added: Record<string, string> = {};
  for (const [name, value] of Object.entries(agent.env ?? {})) {
    if (value !== undefined) setEnvironmentValue(added, name, value);
  }
  if (agent.adapter === claudeAdapter && !(setup === "extend" && agent.use_personal_memory === true)) {
    setEnvironmentValue(added, claudeAutoMemoryOffVariable, "1");
  }
  if (setup === "dmw_only") {
    if (variable === undefined) {
      throw new AgentProfileError(`agents.${agentId}: DMW only needs profile_environment_variable`);
    }
    const directory = agentProfileDirectory(dataDirectory, agentId);
    fs.mkdirSync(directory, { recursive: true });
    setEnvironmentValue(added, variable, directory);
  }
  const alsoPassed = [...(passedToAdapter[agent.adapter ?? ""] ?? []), ...(variable === undefined ? [] : [variable]), ...(agent.env_passthrough ?? [])];
  return childEnvironment({ kind: "agent", alsoPassed }, added, connectorEnvironment);
}

/** The launch of an adapter command, found on `PATH` (a `.cmd` script through `cmd.exe` on Windows). */
export function adapterLaunch(launchCommand: readonly string[], cwd: string, environment: NodeJS.ProcessEnv): ProcessLaunch {
  const found = resolveCommand(launchCommand, environment);
  if (found.kind === "not_found") throw Object.assign(new Error(found.reason), { code: "ENOENT" });
  return { command: found.command, args: found.args, cwd, environment, windowsVerbatimArguments: found.windowsVerbatimArguments };
}
