import fs from "node:fs";
import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { PermissionProfileConfiguration } from "../config/generated/connectorConfiguration.js";

/** The folder one agent session runs in, and whether the connector made it. */
export interface WorkingFolder {
  readonly path: string;
  /** A fresh empty folder per session, deleted when the session closes (CN-8). */
  readonly temporary: boolean;
}

export function sessionFoldersDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "session-folders");
}

export function prepareWorkingFolder(
  profile: PermissionProfileConfiguration,
  configuration: ConnectorConfiguration,
  dataDirectory: string,
): WorkingFolder {
  if (profile.workspace !== "") {
    const workspace = configuration.workspaces[profile.workspace];
    if (workspace === undefined) throw new Error(`No workspace named ${profile.workspace}.`);
    return { path: path.resolve(workspace.path), temporary: false };
  }
  const parent = sessionFoldersDirectory(dataDirectory);
  fs.mkdirSync(parent, { recursive: true });
  return { path: fs.mkdtempSync(path.join(parent, "session-")), temporary: true };
}

export function releaseWorkingFolder(folder: WorkingFolder): void {
  if (!folder.temporary) return;
  try {
    // On Windows an agent that has just exited can hold its folder a moment longer.
    fs.rmSync(folder.path, { recursive: true, force: true, maxRetries: 3 });
  } catch {
    // Still held: closing the session must not fail for it, and the next start removes
    // leftover session folders (removeLeftoverSessionFolders).
  }
}

/** Removes temporary folders left by a connector that stopped without cleaning up. */
export function removeLeftoverSessionFolders(dataDirectory: string): void {
  fs.rmSync(sessionFoldersDirectory(dataDirectory), { recursive: true, force: true });
}
