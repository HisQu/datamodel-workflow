import { createContext, useCallback, useContext, useEffect, useState } from "react";

/**
 * Following the PCs after the person asked one of them for something that changes what it
 * reports (F161): an agent's sign-in there, or its own page opened there. The page that lists the
 * PCs reads them again with its waiting poll while it follows, so the agent's new state shows as
 * soon as the connector reports it, with no reload. Five minutes leave time for a provider's
 * sign-in; each new request starts them again.
 */
export const FOLLOW_MILLISECONDS = 5 * 60_000;

const FollowPcContext = createContext<() => void>(() => undefined);

/** Given by a page that lists the PCs; elsewhere, following does nothing. */
export const FollowPcProvider = FollowPcContext.Provider;

/** Starts following the PCs, where a page lists them. */
export function useFollowPc(): () => void {
  return useContext(FollowPcContext);
}

/** For the page that lists the PCs: whether it follows them now, and the call that starts it. */
export function useFollowing(): { readonly following: boolean; readonly follow: () => void } {
  const [startedAt, setStartedAt] = useState<number | null>(null);
  useEffect(() => {
    if (startedAt === null) return undefined;
    const timer = window.setTimeout(() => { setStartedAt(null); }, FOLLOW_MILLISECONDS);
    return () => { window.clearTimeout(timer); };
  }, [startedAt]);
  const follow = useCallback(() => { setStartedAt(Date.now()); }, []);
  return { following: startedAt !== null, follow };
}
