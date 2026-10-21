import fs from "node:fs";
import path from "node:path";

import { sha256Digest } from "../../protocol/canonicalJson.js";
import type { WorkingFolder } from "../../workspaces/workingFolders.js";
import { claudeAdapter, codexAdapter } from "./adapterLaunch.js";

/**
 * DMW's instructions file in the session folder (agent-profiles.md AP-2). It is a project
 * file, so both harnesses load it after the user's own instructions, and nothing is
 * written into the user's configuration folder.
 */
export const dmwSessionInstructions = [
  "# A DMW turn",
  "",
  "This session runs a turn of a DMW Thread. Other people may read your answer.",
  "",
  "- The turn note in the prompt is your task.",
  "- Use DMW's tools (the `dmw` MCP server) for project data and DMW's skills.",
  "- Do not save notes to your own memory or to files outside this folder. DMW keeps",
  "  memories itself: use its `save_memory` tool when the turn offers it.",
  "",
].join("\n");

const instructionFileNames: Readonly<Record<string, string>> = {
  [claudeAdapter]: "CLAUDE.md",
  [codexAdapter]: "AGENTS.md",
};

/**
 * Writes the instructions into a temporary session folder and returns their digest; `null`
 * for a named workspace, which is the user's folder and gets nothing written to it, or an
 * adapter whose instruction file name DMW does not know.
 */
export function writeSessionInstructions(adapter: string | undefined, folder: WorkingFolder): string | null {
  const fileName = instructionFileNames[adapter ?? ""];
  if (!folder.temporary || fileName === undefined) return null;
  fs.writeFileSync(path.join(folder.path, fileName), dmwSessionInstructions, "utf8");
  return sha256Digest(dmwSessionInstructions);
}
