import fs from "node:fs";
import path from "node:path";

/**
 * Waits out Windows' short locks: a process tree that was just killed can hold its working
 * folder for a second or two, until its last process is gone. Linear backoff, about 3.6 s.
 */
const removalRetries = { maxRetries: 8, retryDelay: 100 } as const;

/**
 * Removes a folder the connector made and resolves whether it is gone; never rejects.
 * Asynchronous on purpose: Node 24's `rmSync` throws `EPERM` at once on Windows and
 * ignores `maxRetries` (F-1), while `fs.promises.rm` retries. A folder still held is
 * left for `removeLeftoverFolders` at the next probe or start.
 */
export async function removeFolder(folder: string): Promise<boolean> {
  try {
    await fs.promises.rm(folder, { recursive: true, force: true, ...removalRetries });
    return true;
  } catch {
    return false;
  }
}

/**
 * Removes every entry of `parent` except those in `inUse`, one by one, so one held folder
 * does not keep the others. Never throws; returns the names it could not remove.
 */
export function removeLeftoverFolders(parent: string, inUse: ReadonlySet<string> = new Set()): string[] {
  let names: string[];
  try {
    names = fs.readdirSync(parent);
  } catch {
    return [];
  }
  return names.filter((name) => {
    const entry = path.join(parent, name);
    if (inUse.has(entry)) return false;
    try {
      fs.rmSync(entry, { recursive: true, force: true });
      return false;
    } catch {
      return true;
    }
  });
}

/** What may count as the connector's own (`forget`, C1-I2). */
export interface RemovalGuard {
  /** Folders never removed, nor any folder that holds one: the person's own and DMW's shared ones. */
  readonly protectedFolders: readonly string[];
  /** The connector's own folders above its files: each must be a real folder, not a link, for what is below to count as the connector's. */
  readonly ownFolders: readonly string[];
}

/** Why something of the connector's stays, and where: the link, the protected folder, or the entry itself. */
export interface KeptEntry {
  readonly kind: "kept";
  readonly path: string;
  readonly reason: "link" | "protected" | "unexpected_entry" | "in_use";
  readonly code?: string;
}

/** What removing one of the connector's own files or folders did. */
export type OwnedRemoval = { readonly kind: "removed" } | { readonly kind: "absent" } | KeptEntry;

/**
 * Whether `root` is a folder the connector may work in and remove: not reached through a link at
 * itself or at one of the guard's own folders above it, a folder, and neither a filesystem root
 * nor a folder that is or holds a protected one. Anything found through a link is not counted as
 * the connector's, so nothing there is listed, signed out or removed.
 */
export function ownedFolder(root: string, guard: RemovalGuard): "folder" | "absent" | KeptEntry {
  const linked = linkedFolderAbove(root, [...guard.ownFolders, root]);
  if (linked !== null) return { kind: "kept", path: linked, reason: "link" };
  const stats = statsOf(root);
  if (!(stats instanceof fs.Stats)) return stats.kind === "absent" ? "absent" : stats;
  if (!stats.isDirectory()) return { kind: "kept", path: root, reason: "unexpected_entry" };
  if (holdsProtectedFolder(root, guard.protectedFolders)) return { kind: "kept", path: root, reason: "protected" };
  return "folder";
}

/**
 * Removes a folder the connector owns with everything in it (`ownedFolder`), never following a
 * link: a link inside goes as the link and its target stays (Node's `rm` removes a Windows
 * junction as a link too). Never rejects; waits out Windows' short locks.
 */
export async function removeOwnedTree(root: string, guard: RemovalGuard): Promise<OwnedRemoval> {
  const state = ownedFolder(root, guard);
  if (state === "absent") return { kind: "absent" };
  if (state !== "folder") return state;
  return await removed(root, true);
}

/**
 * Removes one file the connector owns, unless one of its own folders above it is a link; a file
 * that is a link goes as the link. A folder in its place stays. Never rejects.
 */
export async function removeOwnedFile(file: string, guard: Pick<RemovalGuard, "ownFolders">): Promise<OwnedRemoval> {
  const linked = linkedFolderAbove(file, guard.ownFolders);
  if (linked !== null) return { kind: "kept", path: linked, reason: "link" };
  const stats = statsOf(file);
  if (!(stats instanceof fs.Stats)) return stats;
  if (stats.isDirectory()) return { kind: "kept", path: file, reason: "unexpected_entry" };
  return await removed(file, false);
}

/** The first of `folders` that is `entry` or holds it and is a link (a Windows junction too), or `null`. */
export function linkedFolderAbove(entry: string, folders: readonly string[]): string | null {
  return folders.find((folder) => isSameOrInside(entry, folder) && isLink(folder)) ?? null;
}

function isLink(entry: string): boolean {
  try {
    return fs.lstatSync(entry).isSymbolicLink();
  } catch {
    return false;
  }
}

/**
 * Removes a folder only when it is empty and a folder, not a link to one, and no folder of the guard's
 * own above it is a link (it would be the link's target's folder). Never throws.
 */
export function removeEmptyFolder(folder: string, guard: Pick<RemovalGuard, "ownFolders">): void {
  if (linkedFolderAbove(folder, guard.ownFolders) !== null) return;
  try {
    if (fs.lstatSync(folder).isDirectory()) fs.rmdirSync(folder);
  } catch {
    // Not empty, or gone already: either way nothing of the connector's is left in it.
  }
}

/** Whether `entry` is `folder` or inside it; Windows paths compare case-folded. */
export function isSameOrInside(entry: string, folder: string): boolean {
  const relative = path.relative(comparablePath(folder), comparablePath(entry));
  return relative === "" || (relative.split(path.sep)[0] !== ".." && !path.isAbsolute(relative));
}

export function isSamePath(first: string, second: string): boolean {
  return comparablePath(first) === comparablePath(second);
}

function comparablePath(entry: string): string {
  const resolved = path.resolve(entry);
  return process.platform === "win32" ? resolved.toLowerCase() : resolved;
}

/** Whether `root`, as written or as it resolves, is a filesystem root or is or holds a protected folder. */
function holdsProtectedFolder(root: string, protectedFolders: readonly string[]): boolean {
  const roots = [path.resolve(root), realPathOf(root)];
  if (roots.some((candidate) => path.parse(candidate).root === candidate)) return true;
  const guarded = protectedFolders.flatMap((folder) => [path.resolve(folder), realPathOf(folder)]);
  return guarded.some((folder) => roots.some((candidate) => isSameOrInside(folder, candidate)));
}

function realPathOf(entry: string): string {
  try {
    return fs.realpathSync.native(entry);
  } catch {
    return path.resolve(entry);
  }
}

function statsOf(entry: string): fs.Stats | { readonly kind: "absent" } | KeptEntry {
  try {
    return fs.lstatSync(entry);
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code;
    return code === "ENOENT" ? { kind: "absent" } : { kind: "kept", path: entry, reason: "in_use", ...(code === undefined ? {} : { code }) };
  }
}

async function removed(entry: string, recursive: boolean): Promise<OwnedRemoval> {
  try {
    await fs.promises.rm(entry, { recursive, force: true, ...removalRetries });
    return { kind: "removed" };
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code;
    return { kind: "kept", path: entry, reason: "in_use", ...(code === undefined ? {} : { code }) };
  }
}
