import { createContext, useContext, useMemo, useRef } from "react";

/**
 * How the composer and a missing-route problem open the Thread default's own "Runs with" picker
 * (W-07, S12 decided (a)): the header's row registers itself here, per Thread view, so two tabs
 * showing Threads never reach each other's picker and nothing looks the row up in the page.
 */
export interface RunsWithOpener {
  /** The row says how to open it, and hears whether a failed step holds its picker; the returned function takes that back. */
  readonly register: (open: () => void, onClaimed?: (claimed: boolean) => void) => () => void;
  /** Opens the default's one picker: the claiming step's while one claims it, else the registered row's; nothing while none is shown. */
  readonly open: () => void;
  /**
   * A failed step that ran with the default offers the default's picker itself (#234), so the
   * header's row opens no second one: on its own or by Change, it opens the step's (`open`)
   * instead (Sol r1 S4, r2). The returned function gives it back.
   */
  readonly claim: (open: () => void) => () => void;
}

export const RunsWithOpenerContext = createContext<RunsWithOpener | null>(null);

/** One opener for a Thread view, given to its `RunsWithOpenerContext`. */
export function useRunsWithOpenerSlot(): RunsWithOpener {
  const slot = useRef<{ readonly open: () => void; readonly onClaimed: (claimed: boolean) => void } | null>(null);
  const claims = useRef<(() => void)[]>([]);
  return useMemo(
    () => ({
      register: (open: () => void, onClaimed: (claimed: boolean) => void = () => undefined) => {
        const registered = { open, onClaimed };
        slot.current = registered;
        onClaimed(claims.current.length > 0);
        return () => {
          if (slot.current === registered) slot.current = null;
        };
      },
      open: () => {
        (claims.current.at(-1) ?? slot.current?.open)?.();
      },
      claim: (open: () => void) => {
        claims.current = [...claims.current, open];
        slot.current?.onClaimed(true);
        return () => {
          claims.current = claims.current.filter((claimed) => claimed !== open);
          slot.current?.onClaimed(claims.current.length > 0);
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
