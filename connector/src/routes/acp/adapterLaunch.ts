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
import { childEnvironment, environmentValue, setEnvironmentValue } from "../../childProcess/environment.js";
import type { ProcessLaunch } from "../../childProcess/processTree.js";
import { isCarriedAdapter } from "../../packaged/internalCommands.js";
import { selfCommand } from "../../packaged/packagedRuntime.js";

export { claudeAdapter, codexAdapter };

/** The configuration folder variable of the pinned adapters (CN-3, Q-46). */
const knownProfileVariables: Readonly<Record<string, string>> = {
  [claudeAdapter]: "CLAUDE_CONFIG_DIR",
  [codexAdapter]: "CODEX_HOME",
};

/** Each pinned adapter's configuration folder when its variable is not set, under the home folder. */
const defaultConfigurationFolders: Readonly<Record<string, string>> = {
  [claudeAdapter]: ".claude",
  [codexAdapter]: ".codex",
};

/**
 * Claude Code keeps its login where this names, when set, instead of its configuration folder:
 * its `.credentials.json` and its macOS Keychain entry; empty names the person's own `~/.claude`
 * (Claude Code 2.1.300, C1-P1 qualification F27, F46).
 */
const claudeLoginFolderVariable = "CLAUDE_SECURESTORAGE_CONFIG_DIR";

/**
 * Each pinned adapter's own variables: its configuration folder and where its program is.
 * claude-agent-acp runs Claude Code (`CLAUDE_CODE_EXECUTABLE`), which keeps its login in
 * `CLAUDE_CONFIG_DIR` (on macOS in the keychain), or where `CLAUDE_SECURESTORAGE_CONFIG_DIR`
 * names, and needs Git Bash on Windows; codex-acp runs `codex` (`CODEX_PATH`), which keeps its
 * login in `CODEX_HOME`.
 */
const passedToAdapter: Readonly<Record<string, readonly string[]>> = {
  [claudeAdapter]: ["CLAUDE_CONFIG_DIR", claudeLoginFolderVariable, "CLAUDE_CODE_EXECUTABLE", "CLAUDE_CODE_GIT_BASH_PATH"],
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

/**
 * Whether DMW's own profile folder of the agent may hold a login: it holds anything, or it can't be
 * listed, which the agent's own status then decides. Only its listing is read, never a file in it;
 * a missing folder is the one sure "no login there".
 */
export function dedicatedProfileUsed(dataDirectory: string, agentId: string): boolean {
  try {
    return fs.readdirSync(agentProfileDirectory(dataDirectory, agentId)).length > 0;
  } catch (error) {
    return (error as NodeJS.ErrnoException).code !== "ENOENT";
  }
}

export class AgentProfileError extends Error {}

/**
 * The setup an agent is configured with, in the one vocabulary of the wire and the page
 * (agent-profiles.md AP-1): connector.toml's `profile = "user"` is `extend`, `"dedicated"` is `dmw_only`.
 */
export function configuredSetupOf(agent: Pick<AgentConfiguration, "profile">): AgentSetupKind {
  return agent.profile === "user" ? "extend" : "dmw_only";
}

/**
 * The setup a turn runs with (agent-profiles.md AP-1, AP-6): `extend` only for an agent
 * configured with the user's profile and a turn that does not require DMW only.
 */
export function effectiveAgentSetup(agent: AgentConfiguration, requested: AgentSetupKind = "extend"): AgentSetupKind {
  return configuredSetupOf(agent) === "extend" && requested === "extend" ? "extend" : "dmw_only";
}

/** The agent's configuration folder variable, if DMW knows it. */
export function profileVariableOf(agent: AgentConfiguration): string | undefined {
  return agent.profile_environment_variable ?? knownProfileVariables[agent.adapter ?? ""];
}

/** The variable naming the folder the agent's program itself reads: a pinned adapter's own, else the configured one. */
function programFolderVariableOf(agent: AgentConfiguration): string | undefined {
  return (agent.command === undefined ? knownProfileVariables[agent.adapter ?? ""] : undefined) ?? agent.profile_environment_variable;
}

/**
 * Every variable that selects where the agent keeps its settings or its login: its program's own
 * folder variable, a configured profile variable of another name, and Claude Code's login folder
 * (P5's Sol round 3, S6). In DMW only, each names the dedicated folder.
 */
function folderVariablesOf(agent: AgentConfiguration): string[] {
  const loginFolder = agent.adapter === claudeAdapter && agent.command === undefined ? [claudeLoginFolderVariable] : [];
  const names = [programFolderVariableOf(agent), agent.profile_environment_variable, ...loginFolder].filter((name): name is string => name !== undefined);
  return names.filter((name, index) => names.findIndex((other) => other.toUpperCase() === name.toUpperCase()) === index);
}

/**
 * The configuration folder an agent starts with in `environment`: the folder its variable names,
 * otherwise, for a pinned adapter, its own default under the home folder (`isDefault`); `null` for
 * an agent DMW knows no folder of.
 */
export function agentConfigurationFolder(agent: AgentConfiguration, environment: NodeJS.ProcessEnv, homeFolder: string): { readonly path: string; readonly isDefault: boolean } | null {
  const variable = programFolderVariableOf(agent);
  const configured = variable === undefined ? undefined : environmentValue(environment, variable);
  if (configured !== undefined) return { path: configured, isDefault: false };
  const fallback = defaultConfigurationFolders[agent.adapter ?? ""];
  return agent.command === undefined && fallback !== undefined ? { path: path.join(homeFolder, fallback), isDefault: true } : null;
}

/**
 * Where an agent keeps its login in `environment` when that is not its configuration folder:
 * Claude Code's `CLAUDE_SECURESTORAGE_CONFIG_DIR`, set (empty: the person's own `~/.claude`);
 * `null` where the login is in the configuration folder.
 */
export function agentCredentialFolder(agent: AgentConfiguration, environment: NodeJS.ProcessEnv, homeFolder: string): string | null {
  if (agent.adapter !== claudeAdapter || agent.command !== undefined) return null;
  const name = Object.keys(environment).find((candidate) => candidate.toUpperCase() === claudeLoginFolderVariable);
  const value = name === undefined ? undefined : environment[name];
  if (value === undefined) return null;
  return value === "" ? path.join(homeFolder, ".claude") : value;
}

/**
 * The environment an adapter starts with: the `agent` allow-list of the connector's (never a
 * key, security review M-6), plus the adapter's own variables, its profile variable and the
 * configured `env_passthrough`. `dmw_only` points the agent's own configuration folder at
 * the connector's data folder, so the user's MCP servers, hooks and settings are not loaded
 * (CN-3); `extend` keeps the user's folder and adds DMW's layer (AP-2). Claude Code's auto
 * memory is off in both (AP-4), set after `env`, so configuration cannot turn it back on; a
 * turn's session opener alone lets it in, as `claudeMemoryUse` decides.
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
  // Wherever Claude Code starts, its auto memory is off; only a turn whose `claudeMemoryUse` is "on"
  // lets it in (the session opener), never a sign-in or a status read.
  if (agent.adapter === claudeAdapter) setEnvironmentValue(added, claudeAutoMemoryOffVariable, "1");
  if (setup === "dmw_only") {
    if (variable === undefined) {
      throw new AgentProfileError(`agents.${agentId}: DMW only needs profile_environment_variable`);
    }
    const directory = agentProfileDirectory(dataDirectory, agentId);
    try {
      fs.mkdirSync(directory, { recursive: true });
    } catch (error) {
      // Something else stands where DMW's own folder belongs, or it can't be made: DMW only can't run (N1).
      throw new AgentProfileError(`agents.${agentId}: DMW's own folder ${directory} can't be used (${(error as NodeJS.ErrnoException).code ?? "error"})`, { cause: error });
    }
    // Every folder variable, its login's too, names that folder whatever is configured: set after
    // `env`, replacing every spelling, so no configured value overrides it. Signing DMW's setup out
    // never signs the person's own login out, and no DMW-only turn runs on it (S6).
    for (const name of folderVariablesOf(agent)) setEnvironmentValue(added, name, directory);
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
