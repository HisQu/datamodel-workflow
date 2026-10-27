import { useEffect, useMemo } from "react";
import { useLocation } from "react-router";
import { readThread } from "../../api/threads/threadsApi";
import { subjectRoute, translateLegacyLink } from "./legacyLinks";
import type { AppPath } from "./workspaceTypes";

/**
 * Translates an old link once, when the address holds one (WA-10): `place` puts the pair of
 * routes where they belong, replacing the old address in the history. A Thread's subject is
 * read from the server first; if that fails, the Thread opens alone.
 */
export function useLegacyLinks(place: (main: AppPath, side: AppPath | null) => void): void {
  const { pathname, search, hash } = useLocation();
  const translation = useMemo(() => translateLegacyLink({ pathname, search, hash }), [pathname, search, hash]);

  useEffect(() => {
    if (translation === null) {
      return undefined;
    }
    if (translation.kind === "pair") {
      place(translation.main, translation.side);
      return undefined;
    }
    const controller = new AbortController();
    readThread(translation.threadId, controller.signal).then(
      (thread) => { place(translation.main, subjectRoute(thread.bindings.subject)); },
      () => { if (!controller.signal.aborted) place(translation.main, null); },
    );
    return () => { controller.abort(); };
  }, [translation, place]);
}
