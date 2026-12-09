import { useCallback, useEffect, useRef } from "react";

/**
 * The time a page is shown, for a study's "time on each document": counted while the browser
 * tab is visible, from the page's opening. `take` gives the whole seconds since the last take
 * and keeps the remainder, so no time is counted twice or lost.
 */
export function useVisibleSeconds(): () => number {
  const counted = useRef(0);
  const visibleSince = useRef<number | null>(null);
  useEffect(() => {
    const changed = () => {
      if (document.visibilityState === "visible") {
        visibleSince.current ??= performance.now();
      } else if (visibleSince.current !== null) {
        counted.current += performance.now() - visibleSince.current;
        visibleSince.current = null;
      }
    };
    changed();
    document.addEventListener("visibilitychange", changed);
    return () => { document.removeEventListener("visibilitychange", changed); };
  }, []);
  return useCallback(() => {
    const now = performance.now();
    const total = counted.current + (visibleSince.current === null ? 0 : now - visibleSince.current);
    const seconds = Math.min(3600, Math.floor(total / 1000));
    counted.current = total - seconds * 1000;
    if (visibleSince.current !== null) visibleSince.current = now;
    return seconds;
  }, []);
}
