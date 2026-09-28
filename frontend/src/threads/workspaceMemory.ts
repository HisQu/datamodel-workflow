interface WorkspaceState {
  draft: string;
  scrollTop: number;
  nearBottom: boolean;
}

export interface ThreadRecipeScope {
  ownerId: string;
  projectId: string;
  branch: string;
  threadId: string;
  task: "annotation" | "datamodel";
}

export interface SavedThreadRecipe {
  task: ThreadRecipeScope["task"];
  owner_id: string;
  set_id: string;
  repository: string;
  branch: string;
  commit_sha: string;
  path: string;
}

const RECIPE_PREFIX = "thread-recipe-selection:";

function recipeStorageKey(scope: ThreadRecipeScope): string {
  return RECIPE_PREFIX + JSON.stringify([scope.ownerId, scope.projectId, scope.branch, scope.threadId, scope.task]);
}

function clearStoredRecipes(otherThanOwner?: string): void {
  try {
    for (let index = sessionStorage.length - 1; index >= 0; index -= 1) {
      const itemKey = sessionStorage.key(index);
      if (!itemKey?.startsWith(RECIPE_PREFIX)) continue;
      if (otherThanOwner) {
        try {
          if (JSON.parse(itemKey.slice(RECIPE_PREFIX.length))[0] === otherThanOwner) continue;
        } catch { /* An unreadable selection is removed below. */ }
      }
      sessionStorage.removeItem(itemKey);
    }
  } catch { /* Session storage is optional. */ }
}

export function getThreadRecipeSelection(scope: ThreadRecipeScope): SavedThreadRecipe | null {
  let raw: string | null;
  try { raw = sessionStorage.getItem(recipeStorageKey(scope)); }
  catch { return null; }
  if (raw === null) return null;
  let choice: SavedThreadRecipe;
  try { choice = JSON.parse(raw); }
  catch { throw new Error("invalid stored recipe selection"); }
  if (!choice || choice.task !== scope.task || choice.branch !== scope.branch || choice.owner_id !== scope.ownerId ||
      !/^[a-z][a-z0-9_-]{0,79}$/.test(choice.set_id) || !/^[0-9a-f]{40}$/.test(choice.commit_sha) ||
      typeof choice.repository !== "string" || !choice.repository ||
      typeof choice.path !== "string" || !choice.path) throw new Error("invalid stored recipe selection");
  return choice;
}

export function setThreadRecipeSelection(scope: ThreadRecipeScope, selection: SavedThreadRecipe | null): void {
  try {
    const itemKey = recipeStorageKey(scope);
    if (selection) sessionStorage.setItem(itemKey, JSON.stringify(selection));
    else sessionStorage.removeItem(itemKey);
  } catch { /* Running the current selection still works without session storage. */ }
}

const states = new Map<string, WorkspaceState>();
let currentOwner: string | null = null;
let generation = 0;
const MAX_THREADS = 100;

export function clearThreadWorkspaceMemory(): void {
  states.clear();
  clearStoredRecipes();
  currentOwner = null;
  generation += 1;
}

export function threadWorkspaceGeneration(): number { return generation; }

export function setThreadWorkspaceOwner(ownerId: string | null): void {
  if (ownerId === null) {
    if (currentOwner) {
      states.clear();
      clearStoredRecipes();
      generation += 1;
    }
    currentOwner = null;
    return;
  }
  if (currentOwner && ownerId !== currentOwner) {
    states.clear();
    generation += 1;
  }
  clearStoredRecipes(ownerId);
  currentOwner = ownerId;
}

function key(ownerId: string, branch: string, threadId: string): string {
  return JSON.stringify([ownerId, branch, threadId]);
}

export function getThreadWorkspace(ownerId: string, branch: string, threadId: string): WorkspaceState {
  return states.get(key(ownerId, branch, threadId)) ?? { draft: "", scrollTop: 0, nearBottom: true };
}

export function updateThreadWorkspace(ownerId: string, branch: string, threadId: string, patch: Partial<WorkspaceState>): void {
  const id = key(ownerId, branch, threadId);
  const next = { ...getThreadWorkspace(ownerId, branch, threadId), ...patch };
  states.delete(id);
  states.set(id, next);
  while (states.size > MAX_THREADS) states.delete(states.keys().next().value!);
}
