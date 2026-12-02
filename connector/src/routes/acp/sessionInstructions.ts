import fs from "node:fs";
import path from "node:path";

import { sha256Digest } from "../../protocol/canonicalJson.js";
import type { WorkingFolder } from "../../workspaces/workingFolders.js";
import { claudeAdapter, codexAdapter } from "./adapterLaunch.js";

/**
 * DMW's instructions file in the Run's box (agent-profiles.md AP-2, threads.md T-3c). It is
 * a project file, so both harnesses load it after the user's own instructions, and nothing
 * is written into the user's own folders.
 */
export const dmwSessionInstructions = [
  "# A DMW turn",
  "",
  "This session runs a turn of a DMW Thread. Other people may read your answer.",
  "",
  "- The turn note in the prompt is your task.",
  "- Use DMW's tools (the `dmw` MCP server) for project data and DMW's skills.",
  "- This folder is the Run's: the prompt names what is in it. Keep your own notes in",
  "  `work/`, not in your own memory or outside the folder. DMW keeps memories itself: use",
  "  its `save_memory` tool when the turn offers it.",
  "",
].join("\n");

const instructionFileNames: Readonly<Record<string, string>> = {
  [claudeAdapter]: "CLAUDE.md",
  [codexAdapter]: "AGENTS.md",
};

/**
 * Writes the instructions into the Run's box and returns their digest; `null` for an adapter
 * whose instruction file name DMW does not know.
 */
export function writeSessionInstructions(adapter: string | undefined, folder: Pick<WorkingFolder, "path">): string | null {
  const fileName = instructionFileNames[adapter ?? ""];
  if (fileName === undefined) return null;
  fs.writeFileSync(path.join(folder.path, fileName), dmwSessionInstructions, "utf8");
  return sha256Digest(dmwSessionInstructions);
}
