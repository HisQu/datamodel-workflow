import os from "node:os";

import type { AgentConfiguration } from "../../../config/generated/connectorConfiguration.js";
import { jcsDigest } from "../../../protocol/canonicalJson.js";
import type { AgentSetupKind, AgentSetupRecord, PersonalLayerRecord } from "../../../protocol/messages.js";
import { agentConfigurationFolder, claudeAdapter, codexAdapter } from "../adapterLaunch.js";
import type { ClaudeMemoryUse } from "../claudeSessionOptions.js";
import { inspectClaudePersonalLayer } from "./claudePersonalLayer.js";
import { codexSetupRefusal, inspectCodexPersonalLayer } from "./codexPersonalLayer.js";
import type { PersonalLayerFacts, PersonalSetupRefusal } from "./personalLayerFiles.js";

/**
 * The personal layer of an `extend` turn, by names and digests only (agent-profiles.md
 * AP-3), read from the configuration folder the agent starts with: the folder its
 * variable names in `environment`, otherwise the harness's default under the home folder.
 * `null` for an agent DMW cannot inspect (an adapter the user installed). `claudeMemory` is the
 * turn's decision on Claude Code's own memory (`claudeMemoryUse`), off unless given.
 */
export function inspectPersonalLayer(agent: AgentConfiguration, environment: NodeJS.ProcessEnv, homeFolder: string = os.homedir(), claudeMemory: ClaudeMemoryUse = "off"): PersonalLayerFacts | null {
  const folder = agentConfigurationFolder(agent, environment, homeFolder);
  if (folder === null) return null;
  if (agent.adapter === claudeAdapter) return inspectClaudePersonalLayer({ configurationFolder: folder.path, homeFolder, agent }, folder.isDefault, claudeMemory);
  if (agent.adapter === codexAdapter) return inspectCodexPersonalLayer({ configurationFolder: folder.path, homeFolder, agent });
  return null;
}

/** What DMW switches off for a session (AP-5), by name. */
export interface SwitchedOff {
  readonly servers: readonly string[];
  readonly plugins: readonly string[];
}

/**
 * What DMW switches off (AP-5): for `extend` the servers and plugins the user did not
 * tick, for `dmw_only` every one found in the folder.
 */
export function switchedOff(personal: PersonalLayerFacts | null, setup: AgentSetupKind): SwitchedOff {
  if (personal === null) return { servers: [], plugins: [] };
  if (setup === "extend") return { servers: personal.unticked_servers, plugins: personal.unticked_plugins };
  return { servers: personal.record.mcp_servers.map((server) => server.name), plugins: personal.record.plugins.map((plugin) => plugin.name) };
}

/**
 * Why the turn can't start with the folder it found (`PersonalSetupRefusal`), or `null`: only where a
 * harness can't hold a switch to the turn. Claude Code holds them (live check dmw-c1p9-livecheck-b77fa6d2-1:
 * unticked servers and plugins stay off, and DMW's own server wins over a personal one of its name).
 */
export function personalSetupRefusal(agentId: string, agent: AgentConfiguration, personal: PersonalLayerFacts | null, setup: AgentSetupKind, sessionServers: readonly string[]): PersonalSetupRefusal | null {
  if (personal === null || agent.adapter !== codexAdapter) return null;
  return codexSetupRefusal(agentId, personal, setup, sessionServers);
}

/** What the person reads on the refused turn: what to change, by name; no local path. */
export function personalSetupRefusalDetail(refusal: PersonalSetupRefusal): string {
  switch (refusal.kind) {
    case "memories_on":
      return refusal.file === null
        ? "The agent's own setup has its memories on, which DMW can't keep out of the turn. Turn them off (memories = false under [features] in your Codex config.toml), or run this with DMW only."
        : `DMW's own profile for this agent has its memories on. Set memories = false under [features] in ${refusal.file} in the connector's data folder.`;
    case "server_name_clash":
      return `The agent's own setup has an MCP server with the name of one of DMW's (${refusal.servers.join(", ")}), so DMW's would not load. Rename it, or run this with DMW only.`;
    case "unticked_servers":
      return `The agent's own setup has MCP servers DMW can't switch off: ${refusal.servers.join(", ")}. Tick them for DMW (personal_servers in connector.toml), or run this with DMW only.`;
    case "dedicated_profile_servers":
      return `DMW's own profile for this agent has MCP servers DMW can't switch off: ${refusal.servers.join(", ")}. Remove them from ${refusal.file} in the connector's data folder.`;
  }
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
    setup_digest: jcsDigest({ setup, personal_layer: personal, dmw_layer: dmwLayer }),
  };
}
