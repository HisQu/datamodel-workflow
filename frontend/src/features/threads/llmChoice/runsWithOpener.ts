import { createContext, useContext, useMemo, useRef } from "react";

/**
 * How the composer and a missing-route problem open the Thread default's own "Runs with" picker
 * (W-07, S12 decided (a)): the header's row registers itself here, per Thread view, so two tabs
 * showing Threads never reach each other's picker and nothing looks the row up in the page.
 */
export interface RunsWithOpener {
  /** The row says how to open it, and hears whether a failed step holds its picker; the returned function takes that back. */
  readonly register: (open: () => void, onClaimed?: (claimed: boolean) => void) => () => void;
  /** Opens the registered row's picker; nothing while no row is shown. */
  readonly open: () => void;
  /**
   * A failed step that ran with the default offers the default's picker itself (#234), so the
   * header's row doesn't open a second one on its own; the returned function gives it back.
   */
  readonly claim: () => () => void;
}

export const RunsWithOpenerContext = createContext<RunsWithOpener | null>(null);

/** One opener for a Thread view, given to its `RunsWithOpenerContext`. */
export function useRunsWithOpenerSlot(): RunsWithOpener {
  const slot = useRef<{ readonly open: () => void; readonly onClaimed: (claimed: boolean) => void } | null>(null);
  const claims = useRef(0);
  return useMemo(
    () => ({
      register: (open: () => void, onClaimed: (claimed: boolean) => void = () => undefined) => {
        const registered = { open, onClaimed };
        slot.current = registered;
        onClaimed(claims.current > 0);
        return () => {
          if (slot.current === registered) slot.current = null;
        };
      },
      open: () => {
        slot.current?.open();
      },
      claim: () => {
        claims.current += 1;
        slot.current?.onClaimed(true);
        return () => {
          claims.current -= 1;
          slot.current?.onClaimed(claims.current > 0);
        };
      },
    }),
    [],
  );
}

/** The Thread view's opener; `null` outside a Thread view. */
export function useRunsWithOpener(): RunsWithOpener | null {
  return useContext(RunsWithOpenerContext);
}
