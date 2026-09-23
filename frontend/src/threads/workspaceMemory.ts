interface WorkspaceState {
  draft: string;
  scrollTop: number;
  nearBottom: boolean;
}

const states = new Map<string, WorkspaceState>();
let currentOwner: string | null = null;
let generation = 0;
const MAX_THREADS = 100;

export function clearThreadWorkspaceMemory(): void {
  states.clear();
  currentOwner = null;
  generation += 1;
}

export function threadWorkspaceGeneration(): number { return generation; }

export function setThreadWorkspaceOwner(ownerId: string | null): void {
  if (currentOwner && ownerId !== currentOwner) {
    states.clear();
    generation += 1;
  }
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
