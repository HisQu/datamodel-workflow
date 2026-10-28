/**
 * Pages reached as a detour from the work (F87): the profile, administration, connecting a
 * PC, a review, an item, a release. Their route says so in its `handle`; a layout route that
 * says so covers every page under it. The shell then shows one back control above the page,
 * which returns to the place the detour started from.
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
