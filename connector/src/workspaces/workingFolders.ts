import fs from "node:fs";
import { createHash, randomBytes } from "node:crypto";
import path from "node:path";

import type { ConnectorConfiguration } from "../config/loadConfiguration.js";
import type { PermissionProfileConfiguration } from "../config/generated/connectorConfiguration.js";
import { removeFolder, removeLeftoverFolders } from "../storage/folderRemoval.js";
import { runBoxFolder } from "./runBoxes.js";

/** The folders of one agent session (threads.md T-3c). */
export interface WorkingFolder {
  /** The Run's box: the session's working folder, kept when the session closes. */
  readonly path: string;
  /** The profile's own workspace, opened beside the box; `null` for the box only. */
  readonly namedFolder: string | null;
  /**
   * The session's own folder for Claude Code's auto memory while a turn keeps memory off
   * (agent-profiles.md AP-4): one per opened session, beside the session folders under
   * DMW's data folder, never in the box or a workspace, deleted with the session.
   */
  readonly memoryRedirect: string;
  /** The Thread and agent whose one live session this is. */
  readonly reservation: string;
}

export function sessionFoldersDirectory(dataDirectory: string): string {
  return path.join(dataDirectory, "session-folders");
}

/** One live session per Thread and agent, from opening through closing. */
const reservations = new Set<string>();
const folderReleases = new WeakMap<WorkingFolder, Promise<void>>();
/** The memory folders of sessions not yet released, kept by the leftover sweep. */
const liveMemoryFolders = new Set<string>();

export class WorkingFolderInUseError extends Error {
  constructor() {
    super("This Thread and agent already has a live session. Close it before starting another session.");
  }
}

/** Same allow-list as config/paths.ts; the digest separates lossy and case aliases. */
function sessionName(threadId: string, agentId: string): string {
  const safe = (id: string): string => id.replace(/[^A-Za-z0-9_.-]/g, "_").slice(0, 24);
  const digest = createHash("sha256").update(JSON.stringify([threadId, agentId])).digest("hex").slice(0, 24);
  return `thread-${safe(threadId)}-${safe(agentId)}-${digest}`;
}

export function prepareWorkingFolder(
  profile: PermissionProfileConfiguration,
  configuration: ConnectorConfiguration,
  dataDirectory: string,
  threadId: string,
  agentId: string,
): WorkingFolder {
  let namedFolder: string | null = null;
  if (profile.workspace !== "") {
    const workspace = configuration.workspaces[profile.workspace];
    if (workspace === undefined) throw new Error(`No workspace named ${profile.workspace}.`);
    namedFolder = path.resolve(workspace.path);
  }
  const reservation = sessionName(threadId, agentId);
  if (reservations.has(reservation)) throw new WorkingFolderInUseError();
  reservations.add(reservation);
  const box = runBoxFolder(dataDirectory, threadId);
  // Two live sessions of one Thread can share the box, so the name is the session's own.
  const memoryRedirect = path.resolve(sessionFoldersDirectory(dataDirectory), `${reservation}.${randomBytes(6).toString("hex")}.memory`);
  try {
    fs.mkdirSync(box, { recursive: true });
    liveMemoryFolders.add(memoryRedirect);
    fs.mkdirSync(memoryRedirect, { recursive: true });
    return { path: box, namedFolder, memoryRedirect, reservation };
  } catch (error) {
    reservations.delete(reservation);
    liveMemoryFolders.delete(memoryRedirect);
    throw error;
  }
}

/**
 * Deletes the session's memory folder and frees its Thread and agent; the box stays for the
 * Run's next session. Never rejects. A memory folder an exiting agent still holds on Windows is
 * removed at the next start (removeLeftoverSessionFolders).
 */
export function releaseWorkingFolder(folder: WorkingFolder): Promise<void> {
  const pending = folderReleases.get(folder);
  if (pending !== undefined) return pending;
  const releasing = (async () => {
    await removeFolder(folder.memoryRedirect);
    liveMemoryFolders.delete(folder.memoryRedirect);
    reservations.delete(folder.reservation);
  })();
  folderReleases.set(folder, releasing);
  return releasing;
}

/** Removes memory folders, and session folders of older connectors, left by a connector that stopped without cleaning up. */
export function removeLeftoverSessionFolders(dataDirectory: string): void {
  removeLeftoverFolders(sessionFoldersDirectory(dataDirectory), new Set(liveMemoryFolders));
}
