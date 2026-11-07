import path from "node:path";

import { parse as parseToml } from "smol-toml";

import type { AgentSetupKind } from "../../../protocol/messages.js";
import { agentProfileDirectory } from "../adapterLaunch.js";
import {
  hookCounts,
  instructionFile,
  isRecord,
  readFileOrNull,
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
  const config = readToml(path.join(folder, "config.toml"));
  const ticked = new Set(source.agent.personal_servers ?? []);
  const servers = isRecord(config["mcp_servers"]) ? Object.entries(config["mcp_servers"]) : [];
  const enabledByUser = servers.filter(([, server]) => !(isRecord(server) && server["enabled"] === false)).map(([name]) => name);
  const instructions = instructionFile(path.join(folder, "AGENTS.override.md")) ?? instructionFile(path.join(folder, "AGENTS.md"));
  return {
    record: {
      instruction_files: instructions === null ? [] : [instructions],
      skills: sortedByName([...skillsIn(path.join(folder, "skills")), ...skillsIn(path.join(source.homeFolder, ".agents", "skills"))]),
      mcp_servers: sortedByName(servers.map(([name]) => ({ name, loaded: ticked.has(name) && enabledByUser.includes(name) }))),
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
 * Why a Codex turn can't start with the folder it would use (agent-profiles.md AP-4), or `null`: the folder
 * turns Codex's memories on, which no turn's configuration keeps out of the turn. For DMW's own profile the
 * file is named relative to the connector's data folder (no local path leaves the PC).
 */
export function codexSetupRefusal(agentId: string, personal: PersonalLayerFacts, setup: AgentSetupKind): PersonalSetupRefusal | null {
  if (!personal.memories_on) return null;
  return { kind: "memories_on", file: setup === "dmw_only" ? [...agentProfileDirectory("", agentId).split(path.sep), "config.toml"].join("/") : null };
}

function readToml(filePath: string): Record<string, unknown> {
  const content = readFileOrNull(filePath);
  if (content === null) return {};
  try {
    return parseToml(content.toString("utf8"));
  } catch {
    return {};
  }
}
