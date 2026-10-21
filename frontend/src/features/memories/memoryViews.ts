import { MEMORY_STATES, type MemoryState } from "../../api/threads/memoriesApi";

/** The catalogue's state tab the page opens on. */
export const DEFAULT_MEMORY_VIEW: MemoryState = "active";

/** The query parameter of the Memories page that names its state tab (view state only, UX-1). */
export const MEMORY_STATE_PARAMETER = "state";

/** The state tab an address names, or the default for no or an unknown value. */
export function memoryViewOfSearch(search: string): MemoryState {
  const named = new URLSearchParams(search).get(MEMORY_STATE_PARAMETER);
  return MEMORY_STATES.find((state) => state === named) ?? DEFAULT_MEMORY_VIEW;
}
