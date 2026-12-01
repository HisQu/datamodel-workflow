import os from "node:os";
import path from "node:path";

import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import { jcsDigest } from "../../../protocol/canonicalJson.js";
import type { AgentSetupKind, AgentSetupRecord, DmwSkillRecord, PersonalLayerRecord } from "../../../protocol/messages.js";
import { claudeAdapter, codexAdapter, profileVariableOf } from "../adapterLaunch.js";
import { environmentValue } from "../../../childProcess/environment.js";
import { inspectClaudePersonalLayer } from "./claudePersonalLayer.js";
import { codexSetupRefusal, inspectCodexPersonalLayer } from "./codexPersonalLayer.js";
import type { PersonalLayerFacts, PersonalSetupRefusal } from "./personalLayerFiles.js";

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

/** Why the turn can't start with the folder it found (`PersonalSetupRefusal`), or `null`: only where a harness can't hold it to the turn. */
export function personalSetupRefusal(agentId: string, agent: AgentConfiguration, personal: PersonalLayerFacts | null, setup: AgentSetupKind): PersonalSetupRefusal | null {
  if (personal === null || agent.adapter !== codexAdapter) return null;
  return codexSetupRefusal(agentId, personal, setup);
}

/** What the person reads on the refused turn: what to change, by name; no local path. */
export function personalSetupRefusalDetail(refusal: PersonalSetupRefusal): string {
  return refusal.file === null
    ? "The agent's own setup has its memories on, which DMW can't keep out of the turn. Turn them off (memories = false under [features] in your Codex config.toml), or run this with DMW only."
    : `DMW's own profile for this agent has its memories on. Set memories = false under [features] in ${refusal.file} in the connector's data folder.`;
}


/**
 * The `agent_setup` record of a turn. `setup_digest` covers both layers, so "same setup?"
 * between two runs is digest equality (AP-3).
 */
export function agentSetupRecord(setup: AgentSetupKind, personal: PersonalLayerRecord | null, instructionsDigest: string | null, boxSkills: readonly DmwSkillRecord[] = []): AgentSetupRecord {
  // DMW's skills are files in the Run's box (threads.md T-3c, P-10 route 1) once a session's
  // turn fetched them there; otherwise they reach the agent through DMW's MCP (route 2).
  const dmwLayer: AgentSetupRecord["dmw_layer"] = { instructions_sha256: instructionsDigest, skills: [...boxSkills], skills_offered_by: boxSkills.length > 0 ? "folder" : "mcp" };
  return {
    setup,
    personal_layer: personal,
    dmw_layer: dmwLayer,
    setup_digest: jcsDigest({ setup, personal_layer: personal, dmw_layer: dmwLayer }),
  };
}
