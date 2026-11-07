import fs from "node:fs";
import { createHash, randomBytes } from "node:crypto";
import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { PermissionProfileConfiguration } from "../config/generated/connectorConfiguration.js";
import { removeFolder, removeLeftoverFolders } from "../storage/folderRemoval.js";

/** The folders of one agent session, and whether the connector made its working folder. */
export interface WorkingFolder {
  readonly path: string;
  /** A fresh empty folder per session, deleted when the session closes (CN-8). */
  readonly temporary: boolean;
  /**
   * The session's own folder for Claude Code's auto memory while a turn keeps memory off
   * (agent-profiles.md AP-4): one per opened session, beside the session folders under
   * DMW's data folder, never in a session folder or a workspace, deleted with the session.
   */
  readonly memoryRedirect: string;
}

export function sessionFoldersDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "session-folders");
}

const activeFolders = new Map<string, WorkingFolder>();
const ownedFolders = new WeakSet<WorkingFolder>();
const folderReleases = new WeakMap<WorkingFolder, Promise<void>>();
/** The memory folders of sessions not yet released, kept by the leftover sweep. */
const liveMemoryFolders = new Set<string>();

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
  const sessionFolder = path.resolve(sessionFoldersDirectory(dataDirectory), sessionFolderName(threadId, agentId));
  // Two live sessions of one Thread and agent can share a workspace, so the name is the session's own.
  const memoryRedirect = `${sessionFolder}.${randomBytes(6).toString("hex")}.memory`;
  if (profile.workspace !== "") {
    const workspace = configuration.workspaces[profile.workspace];
    if (workspace === undefined) throw new Error(`No workspace named ${profile.workspace}.`);
    return withMemoryFolder({ path: path.resolve(workspace.path), temporary: false, memoryRedirect });
  }
  const folder: WorkingFolder = { path: sessionFolder, temporary: true, memoryRedirect };
  if (activeFolders.has(folder.path)) throw new WorkingFolderInUseError();
  // Reserve before the first await: an opening or closing session also owns the path.
  activeFolders.set(folder.path, folder);
  ownedFolders.add(folder);
  try {
    if (!await removeFolder(folder.path)) throw new Error("The previous session folder could not be emptied.");
    fs.mkdirSync(folder.path, { recursive: true });
    return withMemoryFolder(folder);
  } catch (error) {
    activeFolders.delete(folder.path);
    throw error;
  }
}

/** Makes the session's memory folder and keeps it from the leftover sweep until release. */
function withMemoryFolder(folder: WorkingFolder): WorkingFolder {
  liveMemoryFolders.add(folder.memoryRedirect);
  try {
    fs.mkdirSync(folder.memoryRedirect, { recursive: true });
    return folder;
  } catch (error) {
    liveMemoryFolders.delete(folder.memoryRedirect);
    throw error;
  }
}

/**
 * Deletes the session's memory folder and a temporary working folder, never a workspace;
 * never rejects. On Windows an agent that has just exited can hold its folder a moment
 * longer; one still held is removed at the next start (removeLeftoverSessionFolders), so
 * closing the session does not fail for it.
 */
export function releaseWorkingFolder(folder: WorkingFolder): Promise<void> {
  const pending = folderReleases.get(folder);
  if (pending !== undefined) return pending;
  const releasing = releaseFolder(folder);
  folderReleases.set(folder, releasing);
  return releasing;
}

async function releaseFolder(folder: WorkingFolder): Promise<void> {
  await removeFolder(folder.memoryRedirect);
  liveMemoryFolders.delete(folder.memoryRedirect);
  if (!folder.temporary) return;
  if (ownedFolders.has(folder) && activeFolders.get(folder.path) !== folder) return;
  await removeFolder(folder.path);
  if (activeFolders.get(folder.path) === folder) activeFolders.delete(folder.path);
}

/** Removes session and memory folders left by a connector that stopped without cleaning up. */
export function removeLeftoverSessionFolders(dataDirectory: string): void {
  removeLeftoverFolders(sessionFoldersDirectory(dataDirectory), new Set([...activeFolders.keys(), ...liveMemoryFolders]));
}
