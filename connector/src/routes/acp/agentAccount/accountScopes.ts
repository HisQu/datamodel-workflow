import { randomUUID } from "node:crypto";
import fs from "node:fs";
import path from "node:path";

import { readJsonFile, writeJsonFileAtomically } from "../../../storage/atomicJsonFile.js";
import { ExclusiveLock, LockBusyError } from "../../../storage/exclusiveLock.js";
import { linkedFolderAbove } from "../../../storage/folderRemoval.js";

/**
 * Who uses an agent's account scope (one login in one configuration folder, `AgentTarget.scope`)
 * across this installation's connector processes, one per server, and its commands (plan C1-P1,
 * invariants I-1 and I-2 of the design note):
 *
 * - an account operation that changes the login holds the scope's operation lock;
 * - each running DMW turn on the scope holds a turn lock of its own;
 * - each side takes its own lock first and then looks at the other's, so a turn and a change
 *   never both go ahead (at the same instant both may give way, never neither);
 * - every change bumps the scope's generation, so a session opened before it is never used again.
 *
 * The locks are `storage/exclusiveLock.ts`'s, which the operating system releases with their
 * holder, so a process that ended holds nothing. Everything lives below the installation's own
 * data folder, never in a person's agent profile: `account-scopes/<key>/operation.lock`,
 * `generation` and `turns/<id>.lock`, each of those folders a real one: a link anywhere below the
 * data folder is refused before anything is written (`AccountScopeFolderError`, P5's Sol round 3,
 * S7). Only turn locks are ever removed, by their holder or once nobody holds them.
 */

/** A turn lock nobody holds and older than this was left by a process that ended. */
const leftoverAfterMilliseconds = 60_000;

const scopeKeyPattern = /^[0-9a-f]{32}$/;

export function accountScopesFolder(dataDirectory: string): string {
  return path.join(dataDirectory, "account-scopes");
}

/** A folder of the account scopes is a link: nothing is read, written or removed through it. */
export class AccountScopeFolderError extends Error {}

/** The scope's folder, made below the data folder; refused when a folder on the way is a link. */
function scopeFolder(dataDirectory: string, scopeKey: string): string {
  if (!scopeKeyPattern.test(scopeKey)) throw new Error("An account scope key is 32 lowercase hex digits.");
  const root = accountScopesFolder(dataDirectory);
  const folder = path.join(root, scopeKey);
  const turns = path.join(folder, "turns");
  const linked = linkedFolderAbove(turns, [root, folder, turns]);
  if (linked !== null) throw new AccountScopeFolderError(`${linked} is a link; DMW keeps its agents' account scopes only in its own data folder.`);
  fs.mkdirSync(turns, { recursive: true });
  return folder;
}

/** A change of the scope's login may go ahead; `changed` bumps its generation, `release` gives the scope back. */
export interface ScopeChange {
  changed(): void;
  release(): void;
}

export type ScopeChangeStart =
  | { readonly kind: "held"; readonly change: ScopeChange }
  | { readonly kind: "busy"; readonly by: "account_operation" | "turn" };

/** A running turn's hold on the scope, and the generation it runs in. */
export interface ScopeTurn {
  readonly generation: number;
  leave(): void;
}

export type ScopeTurnStart = { readonly kind: "entered"; readonly turn: ScopeTurn } | { readonly kind: "busy" };

/** Takes the scope for a change of its login, unless an account operation or a DMW turn holds it. */
export function beginScopeChange(dataDirectory: string, scopeKey: string): ScopeChangeStart {
  const folder = scopeFolder(dataDirectory, scopeKey);
  const operation = tryLock(path.join(folder, "operation.lock"));
  if (operation === null) return { kind: "busy", by: "account_operation" };
  if (anyTurnRunning(path.join(folder, "turns"))) {
    operation.release();
    return { kind: "busy", by: "turn" };
  }
  let released = false;
  return {
    kind: "held",
    change: {
      changed: () => { writeJsonFileAtomically(path.join(folder, "generation"), { generation: generationIn(folder) + 1 }); },
      release: () => {
        if (released) return;
        released = true;
        operation.release();
      },
    },
  };
}

/**
 * Every account scope of the data folder, held as a change of its login holds it (P5's erasure,
 * which removes them): all, or none, with the busy ones named. Only real folders count; a linked
 * `account-scopes` folder or scope folder is never followed. It bumps no generation.
 */
export function holdAccountScopes(dataDirectory: string): { readonly kind: "held"; release(): void } | { readonly kind: "busy"; readonly scopeKeys: readonly string[] } {
  const held: ScopeChange[] = [];
  const busy: string[] = [];
  for (const scopeKey of scopeKeysIn(dataDirectory)) {
    let start: ScopeChangeStart;
    try {
      start = beginScopeChange(dataDirectory, scopeKey);
    } catch (error) {
      // A scope reached through a link is never taken: it stays, as one in use does.
      if (!(error instanceof AccountScopeFolderError)) throw error;
      busy.push(scopeKey);
      continue;
    }
    if (start.kind === "held") held.push(start.change);
    else busy.push(scopeKey);
  }
  const releaseAll = () => { for (const change of held) change.release(); };
  if (busy.length > 0) {
    releaseAll();
    return { kind: "busy", scopeKeys: busy };
  }
  return { kind: "held", release: releaseAll };
}

function scopeKeysIn(dataDirectory: string): string[] {
  const folder = accountScopesFolder(dataDirectory);
  if (linkedFolderAbove(folder, [folder]) !== null || fs.statSync(folder, { throwIfNoEntry: false })?.isDirectory() !== true) return [];
  return fs.readdirSync(folder, { withFileTypes: true }).filter((entry) => entry.isDirectory() && scopeKeyPattern.test(entry.name)).map((entry) => entry.name).sort();
}

/** Enters a DMW turn on the scope, unless an account operation is changing its login. */
export function enterScopeTurn(dataDirectory: string, scopeKey: string): ScopeTurnStart {
  const folder = scopeFolder(dataDirectory, scopeKey);
  const file = path.join(folder, "turns", `${randomUUID()}.lock`);
  const own = tryLock(file);
  // An account operation starting in another process is looking at this new lock at this very
  // moment (`ExclusiveLock.isHeld`'s read): it is changing the login, so the turn gives way (S8).
  if (own === null) return { kind: "busy" };
  const leave = () => {
    own.release();
    fs.rmSync(file, { force: true });
  };
  if (ExclusiveLock.isHeld(path.join(folder, "operation.lock"))) {
    leave();
    return { kind: "busy" };
  }
  let left = false;
  return {
    kind: "entered",
    turn: {
      generation: generationIn(folder),
      leave: () => {
        if (left) return;
        left = true;
        leave();
      },
    },
  };
}

/** The scope's generation now: 0 until its login was first changed through DMW. */
export function scopeGeneration(dataDirectory: string, scopeKey: string): number {
  return generationIn(scopeFolder(dataDirectory, scopeKey));
}

function generationIn(folder: string): number {
  let value: unknown;
  try {
    value = readJsonFile(path.join(folder, "generation"));
  } catch {
    return 0;
  }
  const generation = typeof value === "object" && value !== null ? (value as Record<string, unknown>)["generation"] : undefined;
  return typeof generation === "number" && Number.isSafeInteger(generation) && generation >= 0 ? generation : 0;
}

function tryLock(file: string): ExclusiveLock | null {
  try {
    return ExclusiveLock.acquire(file, 0);
  } catch (error) {
    if (error instanceof LockBusyError) return null;
    throw error;
  }
}

/** Whether a turn lock is held; ones nobody holds any more are removed once they are old enough not to be one being taken. */
function anyTurnRunning(turns: string): boolean {
  let running = false;
  for (const name of fs.readdirSync(turns)) {
    if (!name.endsWith(".lock")) continue;
    const file = path.join(turns, name);
    if (ExclusiveLock.isHeld(file)) {
      running = true;
      continue;
    }
    const changedAt = fs.statSync(file, { throwIfNoEntry: false })?.mtimeMs;
    if (changedAt !== undefined && Date.now() - changedAt > leftoverAfterMilliseconds) fs.rmSync(file, { force: true });
  }
  return running;
}
