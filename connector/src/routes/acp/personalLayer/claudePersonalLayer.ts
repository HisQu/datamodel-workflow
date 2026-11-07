import path from "node:path";

import type { ClaudeMemoryUse } from "../claudeSessionOptions.js";
import {
  hookCounts,
  instructionFile,
  isRecord,
  personalPart,
  readJsonObject,
  skillsIn,
  sortedByName,
  type PersonalLayerFacts,
  type PersonalLayerSource,
} from "./personalLayerFiles.js";

/**
 * Claude Code's personal layer (AP-3). With `CLAUDE_CONFIG_DIR` set, its user settings
 * live in that folder, including `.claude.json`; without it in `~/.claude/` and
 * `~/.claude.json`. Only names are kept from `.claude.json`, which also holds the user's
 * project history. Its memory is as the turn's one decision has it (`claudeMemoryUse`).
 */
export function inspectClaudePersonalLayer(source: PersonalLayerSource, defaultFolder: boolean, memory: ClaudeMemoryUse): PersonalLayerFacts {
  const folder = source.configurationFolder;
  const settings = readJsonObject(path.join(folder, "settings.json")) ?? {};
  const userState = readJsonObject(defaultFolder ? path.join(source.homeFolder, ".claude.json") : path.join(folder, ".claude.json")) ?? {};
  const tickedServers = new Set(source.agent.personal_servers ?? []);
  const tickedPlugins = new Set(source.agent.personal_plugins ?? []);

  const serverNames = isRecord(userState["mcpServers"]) ? Object.keys(userState["mcpServers"]) : [];
  const pluginNames = isRecord(settings["enabledPlugins"])
    ? Object.entries(settings["enabledPlugins"]).filter(([, enabled]) => enabled !== false).map(([name]) => name)
    : [];
  const instructions = instructionFile(path.join(folder, "CLAUDE.md"));
  return {
    record: {
      instruction_files: instructions === null ? [] : [instructions],
      skills: sortedByName(skillsIn(path.join(folder, "skills"))),
      mcp_servers: sortedByName(serverNames.map((name) => personalPart(name, tickedServers.has(name)))),
      plugins: sortedByName(pluginNames.map((name) => ({ ...personalPart(name, tickedPlugins.has(name)), version: null }))),
      hooks: hookCounts(settings["hooks"]),
      // Claude Code can't read its memory without saving notes; `claudeMemoryUse` lets it in only where
      // the server agreed `personal_memory_write/1`, so the record can say saving is on.
      memory_read: memory === "on" ? "on" : "off",
      memory_write: memory === "on" ? "on" : "off",
    },
    unticked_servers: serverNames.filter((name) => !tickedServers.has(name)).sort(),
    unticked_plugins: pluginNames.filter((name) => !tickedPlugins.has(name)).sort(),
    // Claude Code's auto memory is switched for each turn (AP-4), whatever its folder says.
    memories_on: false,
  };
}
