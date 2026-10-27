import type { AppPath, PaneId } from "./workspaceTypes";

/** What the second pane's frame loads; a new key loads it afresh, with its own history. */
export interface SidePaneFrame {
  readonly key: number;
  readonly source: AppPath;
  /** Whether the app inside has reported once: from then on it listens for commands. */
  readonly running: boolean;
}

/**
 * The split view as the owner holds it (WA-10). Closed: `side` is `null`. Open: `side` is
 * the second pane's route, and the address carries it as `split`.
 *
 * The owner's state leads, the address follows: a link inside the main pane names only that
 * pane's path, and the owner adds `split` back. Only `closed` closes the split. A new
 * `split` in the address (Back, a pasted link, swap) opens or replaces the second pane; the
 * path the frame reported itself never reloads it.
 */
export interface SplitState {
  readonly side: AppPath | null;
  /** The address's `split` as last read, so only a change of it counts. */
  readonly addressSide: AppPath | null;
  /** The path the frame last reported: where it already is. */
  readonly reported: AppPath | null;
  readonly frame: SidePaneFrame | null;
  /** The pane last worked in. */
  readonly active: PaneId;
}

export type SplitEvent =
  /** The address's `split` differs from the one last read. */
  | { readonly type: "addressRead"; readonly side: AppPath | null }
  /** The frame went to `path` by itself: a link, its Back button, a command it was sent. */
  | { readonly type: "frameReported"; readonly path: AppPath }
  | { readonly type: "closed" }
  | { readonly type: "activated"; readonly pane: PaneId };

export function initialSplitState(addressSide: AppPath | null): SplitState {
  return {
    side: addressSide,
    addressSide,
    reported: addressSide,
    frame: addressSide === null ? null : { key: 0, source: addressSide, running: false },
    active: "main",
  };
}

export function nextSplitState(state: SplitState, event: SplitEvent): SplitState {
  switch (event.type) {
    case "addressRead": {
      const { side } = event;
      if (side === null) {
        // A link in the main pane dropped `split`; the owner writes it back.
        return { ...state, addressSide: null };
      }
      if (side === state.reported && state.frame !== null) {
        return { ...state, side, addressSide: side };
      }
      return { ...state, side, addressSide: side, reported: side, frame: { key: (state.frame?.key ?? 0) + 1, source: side, running: false } };
    }
    case "frameReported":
      return state.side === null || state.frame === null
        ? state
        : { ...state, side: event.path, reported: event.path, frame: state.frame.running ? state.frame : { ...state.frame, running: true } };
    case "closed":
      // `addressSide` stays until the address drops `split`, so the old address can't reopen it.
      return { ...state, side: null, reported: null, frame: null, active: "main" };
    case "activated":
      return state.active === event.pane || (event.pane === "side" && state.side === null) ? state : { ...state, active: event.pane };
  }
}
