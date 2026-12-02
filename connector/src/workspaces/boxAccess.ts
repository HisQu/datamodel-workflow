import path from "node:path";

import { WorkspaceBoundary } from "./workspaceBoundary.js";

/**
 * Folders and files where agents keep settings that run code: hooks in
 * `.claude/settings.json`, MCP servers in `.mcp.json`, `.codex/config.toml`,
 * `.gemini/settings.json`, skills in `.agents/`. Writing there would turn a write permission
 * into running commands, so no route writes there (security review M-8).
 */
const agentConfigurationFolders: readonly string[] = [".claude", ".codex", ".gemini", ".agents"];
const agentConfigurationFiles: readonly string[] = [".mcp.json"];

/** The Run's box (threads.md T-3c): read and edited by every route, but its read-only folders. */
export interface BoxAccess {
  readonly folder: WorkspaceBoundary;
  /** `inputs/` and the skills: read, never changed. */
  readonly readOnly: readonly WorkspaceBoundary[];
}

export function boxAccessOf(box: { readonly folder: string; readonly readOnly: readonly string[] }): BoxAccess {
  return { folder: new WorkspaceBoundary(box.folder), readOnly: box.readOnly.map((folder) => new WorkspaceBoundary(folder)) };
}

export function isAgentConfiguration(root: WorkspaceBoundary, location: string): boolean {
  const segments = root.reportableLocation(location).toLowerCase().split("/");
  return segments.some((segment) => agentConfigurationFolders.includes(segment)) || agentConfigurationFiles.includes(segments.at(-1) ?? "");
}

/** The one write rule of the box, for the agent's own file tools and the API-key box tools alike. */
export function boxWritable(box: BoxAccess, location: string): boolean {
  return box.folder.contains(location) && !box.readOnly.some((part) => part.contains(location)) && !isAgentConfiguration(box.folder, location);
}

/** What no command may write in the box, for a harness's OS sandbox: its read-only folders and the agents' configuration. */
export function boxProtectedPaths(box: { readonly folder: string; readonly readOnly: readonly string[] }): string[] {
  return [...box.readOnly, ...[...agentConfigurationFolders, ...agentConfigurationFiles].map((name) => path.join(box.folder, name))];
}

/** At a fresh session: what an earlier session wrote into the agents' configuration in the box, to remove before the harness loads it. */
export function boxAgentConfiguration(folder: string): string[] {
  return [...agentConfigurationFolders, ...agentConfigurationFiles].map((name) => path.join(folder, name));
}
