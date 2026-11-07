import fs from "node:fs";
import path from "node:path";

import claudeAdapterManifest from "@agentclientprotocol/claude-agent-acp/package.json" with { type: "json" };
import codexAdapterManifest from "@agentclientprotocol/codex-acp/package.json" with { type: "json" };

import { agentProgramPath, programChoiceOf } from "../../agentPrograms/agentPrograms.js";
import { agentProgramOf, claudeAdapter, codexAdapter } from "../../config/agentCatalogue.js";
import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import { dataDirectoryVariable } from "../../config/paths.js";
import type { AgentSetupKind } from "../../protocol/messages.js";
import { resolveCommand } from "../../childProcess/commandResolution.js";
import { childEnvironment, setEnvironmentValue } from "../../childProcess/environment.js";
import type { ProcessLaunch } from "../../childProcess/processTree.js";
import { isCarriedAdapter } from "../../packaged/internalCommands.js";
import { selfCommand } from "../../packaged/packagedRuntime.js";

export { claudeAdapter, codexAdapter };

/** The configuration folder variable of the pinned adapters (CN-3, Q-46). */
const knownProfileVariables: Readonly<Record<string, string>> = {
  [claudeAdapter]: "CLAUDE_CONFIG_DIR",
  [codexAdapter]: "CODEX_HOME",
};

/**
 * Each pinned adapter's own variables: its configuration folder and where its program is.
 * claude-agent-acp runs Claude Code (`CLAUDE_CODE_EXECUTABLE`), which keeps its login in
 * `CLAUDE_CONFIG_DIR` (on macOS in the keychain) and needs Git Bash on Windows;
 * codex-acp runs `codex` (`CODEX_PATH`), which keeps its login in `CODEX_HOME`.
 */
const passedToAdapter: Readonly<Record<string, readonly string[]>> = {
  [claudeAdapter]: ["CLAUDE_CONFIG_DIR", "CLAUDE_CODE_EXECUTABLE", "CLAUDE_CODE_GIT_BASH_PATH"],
  [codexAdapter]: ["CODEX_HOME", "CODEX_PATH", "CODEX_CA_CERTIFICATE"],
};

/** The version of each adapter the connector carries, from its own manifest. */
const carriedAdapterVersions: Readonly<Record<string, string>> = {
  [claudeAdapter]: claudeAdapterManifest.version,
  [codexAdapter]: codexAdapterManifest.version,
};

/** Claude Code's switch for its auto memory, which reads and writes alike (agent-profiles.md AP-4). */
export const claudeAutoMemoryOffVariable = "CLAUDE_CODE_DISABLE_AUTO_MEMORY";

export type AdapterResolution =
  | { readonly kind: "resolved"; readonly launchCommand: readonly string[]; readonly adapter: { readonly package: string; readonly version: string | null } }
  | { readonly kind: "not_installed"; readonly reason: string };

/**
 * How to start an agent: its configured command, or a carried adapter, which runs as the
 * connector itself (`__adapter`, plan CI-4.1). An adapter whose agent program is missing,
 * the bundled one not downloaded or the person's own not installed, is not installed either.
 */
export function resolveAdapter(agent: AgentConfiguration, dataDirectory: string): AdapterResolution {
  if (agent.command !== undefined) {
    const found = resolveCommand(agent.command);
    if (found.kind === "not_found") return { kind: "not_installed", reason: found.reason };
    return { kind: "resolved", launchCommand: agent.command, adapter: { package: agent.command[0], version: null } };
  }
  const packageName = agent.adapter ?? "";
  if (!isCarriedAdapter(packageName)) return { kind: "not_installed", reason: `the connector does not carry the adapter ${packageName}` };
  const program = agentProgramOf(agent);
  if (program !== null && agentProgramPath(agent, dataDirectory) === null) {
    const reason = programChoiceOf(agent, program) === "bundled" ? `the bundled ${program.name} is not on this PC yet` : `${program.name} is not installed on this PC`;
    return { kind: "not_installed", reason };
  }
  const self = selfCommand(["__adapter", packageName]);
  return {
    kind: "resolved",
    launchCommand: [self.command, ...self.args],
    adapter: { package: packageName, version: carriedAdapterVersions[packageName] ?? null },
  };
}

/** The folder of every agent's DMW-only profile in a data folder, one subfolder per agent ID. */
export function agentProfilesFolder(dataDirectory: string): string {
  return path.join(dataDirectory, "agent-profiles");
}

export function agentProfileDirectory(dataDirectory: string, agentId: string): string {
  return path.join(agentProfilesFolder(dataDirectory), agentId);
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
  // Exactly the program the owner chose, bundled or their own; `env` names their own only.
  const program = agentProgramOf(agent);
  const programPath = agentProgramPath(agent, dataDirectory, connectorEnvironment);
  if (program !== null && program.pathVariable !== null && programPath !== null) {
    setEnvironmentValue(added, program.pathVariable, programPath);
  }
  // A carried adapter is the connector started again: it unpacks its bundled files into this
  // connector's data folder, a test's or another installation's too, never the default one.
  if (isCarriedAdapter(agent.adapter ?? "")) setEnvironmentValue(added, dataDirectoryVariable, dataDirectory);
  const alsoPassed = [...(passedToAdapter[agent.adapter ?? ""] ?? []), ...(variable === undefined ? [] : [variable]), ...(agent.env_passthrough ?? [])];
  return childEnvironment({ kind: "agent", alsoPassed }, added, connectorEnvironment);
}

/** The launch of an adapter command, found on `PATH` (a `.cmd` script through `cmd.exe` on Windows). */
export function adapterLaunch(launchCommand: readonly string[], cwd: string, environment: NodeJS.ProcessEnv): ProcessLaunch {
  const found = resolveCommand(launchCommand, environment);
  if (found.kind === "not_found") throw Object.assign(new Error(found.reason), { code: "ENOENT" });
  return { command: found.command, args: found.args, cwd, environment, windowsVerbatimArguments: found.windowsVerbatimArguments };
}
