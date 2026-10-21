import os from "node:os";
import path from "node:path";

import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import { canonicalJsonText, sha256Digest } from "../../../protocol/canonicalJson.js";
import type { AgentSetupKind, AgentSetupRecord, PersonalLayerRecord } from "../../../protocol/messages.js";
import { claudeAdapter, codexAdapter, profileVariableOf } from "../adapterLaunch.js";
import { inspectClaudePersonalLayer } from "./claudePersonalLayer.js";
import { inspectCodexPersonalLayer } from "./codexPersonalLayer.js";
import type { PersonalLayerFacts } from "./personalLayerFiles.js";

/**
 * The personal layer of an `extend` turn, by names and digests only (agent-profiles.md
 * AP-3), read from the configuration folder the agent starts with: the folder its
 * variable names in `environment`, otherwise the harness's default under the home folder.
 * `null` for an agent DMW cannot inspect (an adapter the user installed).
 */
export function inspectPersonalLayer(agent: AgentConfiguration, environment: NodeJS.ProcessEnv, homeFolder: string = os.homedir()): PersonalLayerFacts | null {
  const variable = profileVariableOf(agent);
  const configured = variable === undefined ? undefined : environmentValue(environment, variable);
  if (agent.adapter === claudeAdapter) {
    return inspectClaudePersonalLayer({ configurationFolder: configured ?? path.join(homeFolder, ".claude"), homeFolder, agent }, configured === undefined);
  }
  if (agent.adapter === codexAdapter) {
    return inspectCodexPersonalLayer({ configurationFolder: configured ?? path.join(homeFolder, ".codex"), homeFolder, agent });
  }
  return null;
}

/**
 * What DMW switches off (AP-5): for `extend` the servers and plugins the user did not
 * tick, for `dmw_only` every one found in the folder.
 */
export function switchedOff(personal: PersonalLayerFacts | null, setup: AgentSetupKind): { servers: readonly string[]; plugins: readonly string[] } {
  if (personal === null) return { servers: [], plugins: [] };
  if (setup === "extend") return { servers: personal.unticked_servers, plugins: personal.unticked_plugins };
  return { servers: personal.record.mcp_servers.map((server) => server.name), plugins: personal.record.plugins.map((plugin) => plugin.name) };
}

function environmentValue(environment: NodeJS.ProcessEnv, name: string): string | undefined {
  const key = Object.keys(environment).find((candidate) => candidate.toUpperCase() === name.toUpperCase());
  const value = key === undefined ? undefined : environment[key];
  return value === undefined || value === "" ? undefined : value;
}

/**
 * The `agent_setup` record of a turn. `setup_digest` covers both layers, so "same setup?"
 * between two runs is digest equality (AP-3).
 */
export function agentSetupRecord(setup: AgentSetupKind, personal: PersonalLayerRecord | null, instructionsDigest: string | null): AgentSetupRecord {
  // DMW's skills reach the agent through DMW's MCP (`read_skill`, P-10 route 2) until the
  // skill folder sync (W2-5) renders them into the session folder.
  const dmwLayer: AgentSetupRecord["dmw_layer"] = { instructions_sha256: instructionsDigest, skills: [], skills_offered_by: "mcp" };
  return {
    setup,
    personal_layer: personal,
    dmw_layer: dmwLayer,
    setup_digest: sha256Digest(canonicalJsonText({ setup, personal_layer: personal, dmw_layer: dmwLayer })),
  };
}
