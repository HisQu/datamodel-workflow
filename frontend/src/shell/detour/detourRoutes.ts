/**
 * Pages reached as a detour from the work (F87): the profile, administration, connecting a
 * PC, a review, an item, a release. Their route says so in its `handle`; a layout route that
 * says so covers every page under it. The shell then shows one back control above the page,
 * which returns to the exact place the detour started from.
 */
export interface DetourHandle {
  readonly detour: true;
}

/** A route `handle` that also marks its pages as a detour. */
export function asDetour<THandle extends object>(handle: THandle): THandle & DetourHandle {
  return { ...handle, detour: true };
}

export function isDetourOfMatches(matches: readonly { readonly handle: unknown }[]): boolean {
  return matches.some(({ handle }) => typeof handle === "object" && handle !== null && "detour" in handle && handle.detour === true);
}

/**
 * React Router's position of the current entry in the session history (`history.state.idx`),
 * or `null` when there is none, as on an entry the router did not write.
 */
export function historyIndexOf(state: unknown): number | null {
  return typeof state === "object" && state !== null && "idx" in state && typeof state.idx === "number" ? state.idx : null;
}

/** Where the work was left: its address, and its history entry when known. */
export interface WorkPlace {
  readonly to: { readonly pathname: string; readonly search: string; readonly hash: string };
  readonly historyIndex: number | null;
}

/**
 * How Back returns: through the browser's history to the very entry the work was left on,
 * when it lies behind the current one, so its scroll position and state come back too;
 * else to its address; else, for a detour opened from a link, to the start page.
 */
export function backTargetOf(work: WorkPlace | null, here: number | null): { readonly steps: number } | { readonly to: WorkPlace["to"] } | null {
  if (work === null) return null;
  if (work.historyIndex !== null && here !== null && work.historyIndex < here) return { steps: work.historyIndex - here };
  return { to: work.to };
}
