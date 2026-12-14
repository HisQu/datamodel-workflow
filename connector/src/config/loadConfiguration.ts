import fs from "node:fs";

import { parse as parseToml } from "smol-toml";

import { agentEnvironmentNameProblem } from "./agentEnvironmentPolicy.js";
import { connectorConfigurationSchema } from "./generated/connectorConfigurationSchema.js";
import { createJsonSchemaValidator } from "../jsonSchema/jsonSchemaValidator.js";
import { withBuiltInAgents } from "./agentCatalogue.js";
import { defaultPermissionProfile, defaultPermissionProfileName } from "./builtInProfiles.js";
import type { ConnectorConfiguration } from "./generated/connectorConfiguration.js";
import { parseServerOrigin, ServerOriginError } from "./serverOrigin.js";

export type { ConnectorConfiguration } from "./generated/connectorConfiguration.js";

export class ConfigurationError extends Error {
  constructor(
    readonly configurationFile: string,
    readonly problems: readonly string[],
  ) {
    super(`Invalid configuration in ${configurationFile}:\n- ${problems.join("\n- ")}`);
  }
}

const configurationValidator = createJsonSchemaValidator<ConnectorConfiguration>(connectorConfigurationSchema, {
  applyDefaults: true,
});

/** Loads connector.toml; a missing file is an empty configuration with every default. */
export function loadConfiguration(configurationFile: string): ConnectorConfiguration {
  return parseConfiguration(readConfigurationText(configurationFile), configurationFile);
}

/**
 * connector.toml's text, `""` for a missing file. A file the PC does not let DMW read (locked,
 * no permission) is a ConfigurationError naming only the error's code, refused like one DMW
 * cannot change safely, never a crash of whoever asked.
 */
export function readConfigurationText(configurationFile: string): string {
  try {
    return fs.existsSync(configurationFile) ? fs.readFileSync(configurationFile, "utf8") : "";
  } catch (error) {
    throw new ConfigurationError(configurationFile, [`it could not be read (${(error as NodeJS.ErrnoException).code ?? "unknown error"})`]);
  }
}

export function parseConfiguration(tomlText: string, configurationFile: string): ConnectorConfiguration {
  let raw: unknown;
  try {
    raw = parseToml(tomlText);
  } catch (error) {
    throw new ConfigurationError(configurationFile, [`not valid TOML: ${(error as Error).message}`]);
  }
  const checked = configurationValidator.check(withDefaults(raw));
  if (!checked.valid) {
    throw new ConfigurationError(
      configurationFile,
      checked.violations.map((violation) => `${violation.path}: ${violation.message}`),
    );
  }
  const configuration = checked.value;
  configuration.permission_profiles[defaultPermissionProfileName] ??= { ...defaultPermissionProfile };
  // An agent turned off is not there for anything else in the connector.
  configuration.agents = Object.fromEntries(Object.entries(configuration.agents).filter(([, agent]) => agent?.enabled !== false));
  const problems = crossReferenceProblems(configuration);
  if (problems.length > 0) throw new ConfigurationError(configurationFile, problems);
  return configuration;
}

/** The parsed file with the built-in agents added (F49); anything that is not a table is left to the validator. */
function withDefaults(raw: unknown): unknown {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) return raw;
  const table = withRetiredKeysRead(raw as Record<string, unknown>);
  return { ...table, agents: withBuiltInAgents(table["agents"]) };
}

const isTable = (value: unknown): value is Record<string, unknown> => value !== null && typeof value === "object" && !Array.isArray(value);

/**
 * Keys an older connector.toml may hold, so it still loads. `[agents.<id>] permission_mode`
 * and its older name `restrictive_mode` are dropped: each Run chooses its permission mode now
 * (connector.md TA-3; Johannes, 2 Dec 17:22). From before tool approval followed the agent's
 * permission mode (28 Oct), `[tool_consent]` `mode`, `trusted_projects` and
 * `auto_approve` are dropped, since the mode now decides whether a run asks (a run they let
 * through unasked is asked again). `[tool_consent] web_app_answers` is dropped too: the web app
 * is where a waiting tool is answered (Johannes, 3 Nov 18:47). `[tool_runtimes.python] uv`
 * is dropped: the connector always runs its own pinned uv, never the PC's (Johannes, 17 Nov
 * 09:07). The one writer never writes them. Remove once no such file is in use.
 */
function withRetiredKeysRead(table: Record<string, unknown>): Record<string, unknown> {
  const agents = isTable(table["agents"])
    ? Object.fromEntries(Object.entries(table["agents"]).map(([agentId, agent]) => {
      if (!isTable(agent)) return [agentId, agent];
      const { restrictive_mode: _older, permission_mode: _retired, ...rest } = agent;
      return [agentId, rest];
    }))
    : table["agents"];
  const consent = table["tool_consent"];
  const toolConsent = isTable(consent) ? Object.fromEntries(Object.entries(consent).filter(([key]) => !["mode", "trusted_projects", "auto_approve", "web_app_answers"].includes(key))) : consent;
  const limits = isTable(table["limits"]) ? withRetiredLimitsRead(table["limits"]) : table["limits"];
  const runtimes = table["tool_runtimes"];
  const python = isTable(runtimes) ? runtimes["python"] : undefined;
  const toolRuntimes = isTable(runtimes) && isTable(python) ? { ...runtimes, python: Object.fromEntries(Object.entries(python).filter(([key]) => key !== "uv")) } : runtimes;
  return {
    ...table,
    ...(agents === undefined ? {} : { agents }),
    ...(toolConsent === undefined ? {} : { tool_consent: toolConsent }),
    ...(limits === undefined ? {} : { limits }),
    ...(toolRuntimes === undefined ? {} : { tool_runtimes: toolRuntimes }),
  };
}

/**
 * A `[limits]` table written before `agents_at_once` (PK-2, 31 Oct) is read into it, the
 * PC owner's file left as it is: a limit the owner changed is kept, `maximum_agent_processes`
 * before `maximum_concurrent_turns`; unchanged ones give the new default. With
 * `agents_at_once` written, the old keys are ignored. The PC's page comments them out when it
 * writes the setting (`ConfigurationWriter.setAgentsAtOnce`).
 */
function withRetiredLimitsRead(limits: Record<string, unknown>): Record<string, unknown> {
  const { maximum_agent_processes: processes, maximum_concurrent_turns: turns, ...rest } = limits;
  if ("agents_at_once" in rest) return rest;
  // Their defaults before PK-2: 4 agent processes, 2 turns.
  const changed = processes !== undefined && processes !== 4 ? processes : turns !== undefined && turns !== 2 ? turns : undefined;
  return changed === undefined ? rest : { ...rest, agents_at_once: changed };
}

function crossReferenceProblems(configuration: ConnectorConfiguration): string[] {
  const problems: string[] = [];
  for (const server of configuration.servers) {
    try {
      parseServerOrigin(server.origin);
    } catch (error) {
      if (!(error instanceof ServerOriginError)) throw error;
      problems.push(`servers: ${error.message}`);
    }
  }
  for (const [agentId, agent] of Object.entries(configuration.agents)) {
    if (agent === undefined) continue;
    const names = [...Object.keys(agent.env ?? {}), ...(agent.env_passthrough ?? []), ...(agent.profile_environment_variable === undefined ? [] : [agent.profile_environment_variable])];
    for (const name of names) {
      const problem = agentEnvironmentNameProblem(name);
      if (problem !== undefined) problems.push(`agents.${agentId}: ${name}: ${problem}`);
    }
    if ((agent.adapter === undefined) === (agent.command === undefined)) {
      problems.push(`agents.${agentId}: set exactly one of adapter and command`);
    }
  }
  for (const [routeId, route] of Object.entries(configuration.api_routes)) {
    if (route === undefined) continue;
    // GTA calls the native providers at their own address; only a compatible server needs one.
    if ((route.api === "openai_compatible") !== (route.base_url !== undefined)) {
      problems.push(`api_routes.${routeId}: base_url is required for openai_compatible and not allowed otherwise`);
    }
  }
  for (const [name, skillServer] of Object.entries(configuration.skill_servers)) {
    if (skillServer === undefined) continue;
    if ((skillServer.command === undefined) === (skillServer.url === undefined)) {
      problems.push(`skill_servers.${name}: set exactly one of command and url`);
    }
  }
  for (const [name, profile] of Object.entries(configuration.permission_profiles)) {
    if (profile === undefined) continue;
    if (profile.workspace !== "" && configuration.workspaces[profile.workspace] === undefined) {
      problems.push(`permission_profiles.${name}: no workspace named ${profile.workspace}`);
    }
    if (profile.item_tools_workspace !== "none" && profile.workspace === "") {
      problems.push(`permission_profiles.${name}: item_tools_workspace needs the profile to name a workspace`);
    }
    for (const skillServer of profile.skill_servers) {
      if (configuration.skill_servers[skillServer] === undefined) {
        problems.push(`permission_profiles.${name}: no skill server named ${skillServer}`);
      }
    }
  }
  return problems;
}
