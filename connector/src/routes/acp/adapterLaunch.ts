import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

import type { AgentConfiguration } from "../../config/generated/connectorConfiguration.js";
import { resolveCommand } from "../../process/commandResolution.js";
import type { ProcessLaunch } from "../../process/processTree.js";
import { agentBaseEnvironment } from "./agentEnvironment.js";

/** The configuration folder variable of the pinned adapters (CN-3, Q-46). */
const knownProfileVariables: Readonly<Record<string, string>> = {
  "@agentclientprotocol/claude-agent-acp": "CLAUDE_CONFIG_DIR",
  "@agentclientprotocol/codex-acp": "CODEX_HOME",
};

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
 * The environment an adapter starts with: an allow-list of the connector's, never a key
 * (`agentBaseEnvironment`, security review M-6). A dedicated profile points the agent's
 * own configuration folder at the connector's data folder, so the user's other MCP
 * servers, hooks and settings are not loaded into a Thread other people steer (CN-3).
 */
export function adapterEnvironment(
  agentId: string,
  agent: AgentConfiguration,
  dataDirectory: string,
  baseEnvironment: NodeJS.ProcessEnv = process.env,
): NodeJS.ProcessEnv {
  const variable = agent.profile_environment_variable ?? knownProfileVariables[agent.adapter ?? ""];
  const environment = agentBaseEnvironment(agent.adapter, variable, baseEnvironment);
  for (const name of agent.env_passthrough ?? []) {
    const source = Object.keys(baseEnvironment).find((candidate) => candidate.toUpperCase() === name.toUpperCase());
    if (source !== undefined && baseEnvironment[source] !== undefined) setEnvironmentValue(environment, name, baseEnvironment[source]);
  }
  for (const [name, value] of Object.entries(agent.env ?? {})) {
    if (value !== undefined) setEnvironmentValue(environment, name, value);
  }
  if (agent.profile === "user") return environment;
  if (variable === undefined) {
    throw new AgentProfileError(`agents.${agentId}: a dedicated profile needs profile_environment_variable`);
  }
  const directory = agentProfileDirectory(dataDirectory, agentId);
  fs.mkdirSync(directory, { recursive: true });
  setEnvironmentValue(environment, variable, directory);
  return environment;
}

/** The launch of an adapter command, found on `PATH` (a `.cmd` script through `cmd.exe` on Windows). */
export function adapterLaunch(launchCommand: readonly string[], cwd: string, environment: NodeJS.ProcessEnv): ProcessLaunch {
  const found = resolveCommand(launchCommand, environment);
  if (found.kind === "not_found") throw Object.assign(new Error(found.reason), { code: "ENOENT" });
  return { command: found.command, args: found.args, cwd, environment, windowsVerbatimArguments: found.windowsVerbatimArguments };
}

/** Remove case aliases too: Windows treats them as the same variable. */
function setEnvironmentValue(environment: NodeJS.ProcessEnv, name: string, value: string): void {
  for (const existing of Object.keys(environment)) {
    if (existing.toUpperCase() === name.toUpperCase()) Reflect.deleteProperty(environment, existing);
  }
  environment[name] = value;
}
