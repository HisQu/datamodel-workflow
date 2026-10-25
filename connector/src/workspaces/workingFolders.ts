import fs from "node:fs";
import { createHash } from "node:crypto";
import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { PermissionProfileConfiguration } from "../config/generated/connectorConfiguration.js";
import { removeFolder, removeLeftoverFolders } from "../storage/folderRemoval.js";

/** The folder one agent session runs in, and whether the connector made it. */
export interface WorkingFolder {
  readonly path: string;
  /** A fresh empty folder per session, deleted when the session closes (CN-8). */
  readonly temporary: boolean;
}

export function sessionFoldersDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "session-folders");
}

const activeFolders = new Map<string, WorkingFolder>();
const ownedFolders = new WeakSet<WorkingFolder>();
const folderReleases = new WeakMap<WorkingFolder, Promise<void>>();

export class WorkingFolderInUseError extends Error {
  constructor() {
    super("This Thread and agent already has a live session. Close it before starting another session.");
  }
}

/** Same allow-list as config/paths.ts; the digest separates lossy and case aliases. */
function sessionFolderName(threadId: string, agentId: string): string {
  const safe = (id: string): string => id.replace(/[^A-Za-z0-9_.-]/g, "_").slice(0, 24);
  const digest = createHash("sha256").update(JSON.stringify([threadId, agentId])).digest("hex").slice(0, 24);
  return `thread-${safe(threadId)}-${safe(agentId)}-${digest}`;
}

export async function prepareWorkingFolder(
  profile: PermissionProfileConfiguration,
  configuration: ConnectorConfiguration,
  dataDirectory: string,
  threadId: string,
  agentId: string,
): Promise<WorkingFolder> {
  if (profile.workspace !== "") {
    const workspace = configuration.workspaces[profile.workspace];
    if (workspace === undefined) throw new Error(`No workspace named ${profile.workspace}.`);
    return { path: path.resolve(workspace.path), temporary: false };
  }
  const parent = sessionFoldersDirectory(dataDirectory);
  const folder: WorkingFolder = { path: path.resolve(parent, sessionFolderName(threadId, agentId)), temporary: true };
  if (activeFolders.has(folder.path)) throw new WorkingFolderInUseError();
  // Reserve before the first await: an opening or closing session also owns the path.
  activeFolders.set(folder.path, folder);
  ownedFolders.add(folder);
  try {
    if (!await removeFolder(folder.path)) throw new Error("The previous session folder could not be emptied.");
    fs.mkdirSync(folder.path, { recursive: true });
    return folder;
  } catch (error) {
    activeFolders.delete(folder.path);
    throw error;
  }
}

/**
 * Deletes a temporary folder; never rejects. On Windows an agent that has just exited can
 * hold its folder a moment longer; one still held is removed at the next start
 * (removeLeftoverSessionFolders), so closing the session does not fail for it.
 */
export function releaseWorkingFolder(folder: WorkingFolder): Promise<void> {
  const pending = folderReleases.get(folder);
  if (pending !== undefined) return pending;
  const releasing = releaseFolder(folder);
  folderReleases.set(folder, releasing);
  return releasing;
}

async function releaseFolder(folder: WorkingFolder): Promise<void> {
  if (!folder.temporary) return;
  if (ownedFolders.has(folder) && activeFolders.get(folder.path) !== folder) return;
  await removeFolder(folder.path);
  if (activeFolders.get(folder.path) === folder) activeFolders.delete(folder.path);
}

/** Removes temporary folders left by a connector that stopped without cleaning up. */
export function removeLeftoverSessionFolders(dataDirectory: string): void {
  removeLeftoverFolders(sessionFoldersDirectory(dataDirectory), new Set(activeFolders.keys()));
}
