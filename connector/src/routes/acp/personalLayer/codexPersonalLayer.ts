import path from "node:path";

import { parse as parseToml } from "smol-toml";

import {
  hookCounts,
  instructionFile,
  isRecord,
  readFileOrNull,
  skillsIn,
  sortedByName,
  type PersonalLayerFacts,
  type PersonalLayerSource,
} from "./personalLayerFiles.js";

/**
 * Codex's personal layer (AP-3): `$CODEX_HOME/AGENTS.md` (or its override),
 * `config.toml`'s `[mcp_servers]` and hooks, and the user's skills in
 * `$CODEX_HOME/skills/` and `~/.agents/skills/`. Codex plugins and apps stay off in every
 * DMW turn (codexSessionConfig), so none are listed.
 */
export function inspectCodexPersonalLayer(source: PersonalLayerSource): PersonalLayerFacts {
  const folder = source.configurationFolder;
  const config = readToml(path.join(folder, "config.toml"));
  const ticked = new Set(source.agent.personal_servers ?? []);
  const servers = isRecord(config["mcp_servers"]) ? Object.entries(config["mcp_servers"]) : [];
  const enabledByUser = servers.filter(([, server]) => !(isRecord(server) && server["enabled"] === false)).map(([name]) => name);
  const instructions = instructionFile(path.join(folder, "AGENTS.override.md")) ?? instructionFile(path.join(folder, "AGENTS.md"));
  const features = isRecord(config["features"]) ? config["features"] : {};
  return {
    record: {
      instruction_files: instructions === null ? [] : [instructions],
      skills: sortedByName([...skillsIn(path.join(folder, "skills")), ...skillsIn(path.join(source.homeFolder, ".agents", "skills"))]),
      mcp_servers: sortedByName(servers.map(([name]) => ({ name, loaded: ticked.has(name) && enabledByUser.includes(name) }))),
      plugins: [],
      hooks: hookCounts(config["hooks"]),
      // Generating memories is always off (AP-4); reading follows the user's own switch.
      memory_read: features["memories"] === true ? "on" : "off",
      memory_write: "off",
    },
    unticked_servers: enabledByUser.filter((name) => !ticked.has(name)).sort(),
    unticked_plugins: [],
  };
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
