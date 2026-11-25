import { useEffect, useRef } from "react";
import type { UiError } from "../../../errors/uiError";
import { useSubmission } from "../../../shared/state/useSubmission";
import type { TurnRoute } from "../hosting/routeChoices";

/** A route's save into the Run's settings, as the row and the retry see it. */
export interface RouteSave {
  readonly saving: boolean;
  /** Why the last choice wasn't saved, until the route changes (`null`: nothing refused). */
  readonly refused: UiError | null;
  readonly save: (action: () => Promise<void>) => void;
}

/**
 * Saves a choice for `route`, the route in the Run's settings now. A refused save stays said,
 * and holds the retry (#234, review R2-02), until the route itself changes: by the next save, or
 * by a settings change from anywhere else, which supersedes it.
 */
export function useRouteSave(route: TurnRoute | null): RouteSave {
  const { state, submit, reset } = useSubmission();
  const key = JSON.stringify(route);
  const refusedFor = useRef(key);
  const failed = state.status === "failed";
  useEffect(() => {
    if (!failed) {
      refusedFor.current = key;
    } else if (refusedFor.current !== key) {
      reset();
    }
  }, [failed, key, reset]);
  return { saving: state.status === "submitting", refused: failed ? state.error : null, save: submit };
}
