/**
 * Pages reached as a detour from the work (F87): the profile, administration, connecting a
 * PC, a review, an item, a release. Their route says so in its `handle`; a layout route that
 * says so covers every page under it. The shell then shows one back control above the page,
 * which returns to the place the detour started from.
 */
export interface DetourHandle {
  readonly detour: true;
  /**
   * Where Back goes when no work place is known, as on a page another site sent the browser
   * to; the start page when unset.
   */
  readonly returnTo?: string;
}

/** A route `handle` that also marks its pages as a detour. */
export function asDetour<THandle extends object>(handle: THandle, returnTo?: string): THandle & DetourHandle {
  return returnTo === undefined ? { ...handle, detour: true } : { ...handle, detour: true, returnTo };
}

/** The deepest matched route's detour, or `null` on a page of the work. */
export function detourOfMatches(matches: readonly { readonly handle: unknown }[]): DetourHandle | null {
  for (const { handle } of [...matches].reverse()) {
    if (typeof handle === "object" && handle !== null && "detour" in handle && handle.detour === true) return handle as DetourHandle;
  }
  return null;
}
