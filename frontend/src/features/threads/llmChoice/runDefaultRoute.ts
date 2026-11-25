import { createContext, useContext } from "react";
import type { UiError } from "../../../errors/uiError";
import type { TurnRoute } from "../hosting/routeChoices";
import type { LlmChoice } from "./LlmPicker";
import type { RunLlmChoices } from "./useRunLlmChoices";

/** Where the default's picker and its warning show: the header's row, or a failed step that ran with the default. */
export type DefaultRouteSurface = "header" | "step";

/**
 * The Run's default LLM as one "Runs with" (W-07, F106: the LLM is chosen per Run): one read of
 * what the host's PCs offer for it, one picker, one save, shared by every row that shows it. The
 * header's row shows it; while a failed step that ran with it is on screen, that step does, so the
 * replacement is chosen where the retry is (#234), and the header's row says only what it is.
 */
export interface RunDefaultRoute {
  readonly route: TurnRoute | null;
  readonly read: RunLlmChoices;
  /** Where its picker and warning show now. */
  readonly surface: DefaultRouteSurface;
  readonly picking: boolean;
  readonly setPicking: (picking: boolean) => void;
  /** Opens the picker where it shows, scrolled into view: for the composer and the header's Change. */
  readonly open: () => void;
  readonly choose: (choice: LlmChoice) => void;
  readonly saving: boolean;
  /** Why the last choice wasn't saved, until the route changes: the retry waits meanwhile (review R2-02). */
  readonly saveError: UiError | null;
  /** A row says where it is, to be scrolled to; the returned function takes that back. */
  readonly place: (surface: DefaultRouteSurface, scroll: () => void) => () => void;
  /** A failed step that ran with the default holds its picker while it is shown; the returned function gives it back. */
  readonly hold: () => () => void;
}

export const RunDefaultRouteContext = createContext<RunDefaultRoute | null>(null);

/** The Run view's default route; `null` outside a Run view. */
export function useRunDefaultRoute(): RunDefaultRoute | null {
  return useContext(RunDefaultRouteContext);
}
