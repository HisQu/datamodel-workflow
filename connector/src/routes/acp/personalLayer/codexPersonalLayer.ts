import path from "node:path";

import type { AgentSetupKind } from "../../../protocol/messages.js";
import { agentProfileDirectory } from "../adapterLaunch.js";
import {
  hookCounts,
  instructionFile,
  isRecord,
  personalPart,
  readTomlFile,
  skillsIn,
  sortedByName,
  type PersonalLayerFacts,
  type PersonalLayerSource,
  type PersonalSetupRefusal,
} from "./personalLayerFiles.js";

/**
 * Codex's personal layer (AP-3): `$CODEX_HOME/AGENTS.md` (or its override),
 * `config.toml`'s `[mcp_servers]` and hooks, and the user's skills in
 * `$CODEX_HOME/skills/` and `~/.agents/skills/`. Codex plugins, apps and memories stay off in
 * every DMW turn (codexSessionConfig), so no plugin is listed and memory is off.
 */
export function inspectCodexPersonalLayer(source: PersonalLayerSource): PersonalLayerFacts {
  const folder = source.configurationFolder;
  const config = readTomlFile(path.join(folder, "config.toml"));
  const ticked = new Set(source.agent.personal_servers ?? []);
  const servers = isRecord(config["mcp_servers"]) ? Object.entries(config["mcp_servers"]) : [];
  const enabledByUser = servers.filter(([, server]) => !(isRecord(server) && server["enabled"] === false)).map(([name]) => name);
  const instructions = instructionFile(path.join(folder, "AGENTS.override.md")) ?? instructionFile(path.join(folder, "AGENTS.md"));
  return {
    record: {
      instruction_files: instructions === null ? [] : [instructions],
      skills: sortedByName([...skillsIn(path.join(folder, "skills")), ...skillsIn(path.join(source.homeFolder, ".agents", "skills"))]),
      // A server the person switched off themselves is not part of their setup.
      mcp_servers: sortedByName(enabledByUser.map((name) => personalPart(name, ticked.has(name)))),
      plugins: [],
      hooks: hookCounts(config["hooks"]),
      memory_read: "off",
      memory_write: "off",
    },
    unticked_servers: enabledByUser.filter((name) => !ticked.has(name)).sort(),
    unticked_plugins: [],
    // Codex uses memories as this folder's config.toml says, whatever the turn's own configuration
    // says (live check dmw-c1p9-codexmem-fix-9213335c-2): its default is off.
    memories_on: isRecord(config["features"]) && config["features"]["memories"] === true,
  };
}

/**
 * Why a Codex turn can't run with the configuration folder it would start with, or `null`. A file DMW's own
 * profile holds is named relative to the connector's data folder (no local path leaves the PC).
 * - The folder turns Codex's memories on (agent-profiles.md AP-4), which no turn's configuration keeps out of
 *   the turn (live check dmw-c1p9-codexmem-fix-9213335c-2).
 * - Codex can't keep one of that folder's MCP servers off (RGC-1; design note A3): codex-acp 2.2.2 replaces
 *   `CODEX_CONFIG`'s `mcp_servers` with the session's servers, and Codex 0.160.1 ignores a dotted
 *   `mcp_servers.<name>.enabled` (live check dmw-c1p9-livecheck-b77fa6d2-1, 7 Nov); and codex-acp skips a
 *   session server the folder already names. `dmw_only`: DMW's own profile, which has no other fallback, holds
 *   servers. `extend`: a personal server takes the name of one of DMW's session servers, or one is not ticked.
 */
export function codexSetupRefusal(agentId: string, personal: PersonalLayerFacts, setup: AgentSetupKind, sessionServers: readonly string[]): PersonalSetupRefusal | null {
  const dedicatedFile = [...agentProfileDirectory("", agentId).split(path.sep), "config.toml"].join("/");
  if (personal.memories_on) return { kind: "memories_on", file: setup === "dmw_only" ? dedicatedFile : null };
  const servers = personal.record.mcp_servers.map((server) => server.name);
  if (setup === "dmw_only") {
    return servers.length === 0 ? null : { kind: "dedicated_profile_servers", servers, file: dedicatedFile };
  }
  const clashing = servers.filter((name) => sessionServers.includes(name));
  if (clashing.length > 0) return { kind: "server_name_clash", servers: clashing };
  return personal.unticked_servers.length === 0 ? null : { kind: "unticked_servers", servers: personal.unticked_servers };
}
