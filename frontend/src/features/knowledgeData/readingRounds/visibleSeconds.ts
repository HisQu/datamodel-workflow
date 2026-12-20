import { useEffect, useRef } from "react";

/**
 * The time a page is shown, for a study's "time on each document": counted while its work tab
 * is the active one (`active`) and the browser tab is visible. Whenever counting stops (the tab
 * is hidden or left, the page closes) the whole seconds counted go to `save`; a remainder under
 * a second waits for the next stop, so no time is counted twice or lost.
 */
export function useShownSeconds(active: boolean, save: (seconds: number) => void): void {
  const counted = useRef(0);
  const shownSince = useRef<number | null>(null);
  const latestSave = useRef(save);
  useEffect(() => {
    latestSave.current = save;
  }, [save]);
  useEffect(() => {
    const stop = () => {
      if (shownSince.current !== null) counted.current += performance.now() - shownSince.current;
      shownSince.current = null;
      const seconds = Math.min(3600, Math.floor(counted.current / 1000));
      if (seconds === 0) return;
      counted.current -= seconds * 1000;
      latestSave.current(seconds);
    };
    const changed = () => {
      if (active && document.visibilityState === "visible") shownSince.current ??= performance.now();
      else stop();
    };
    changed();
    document.addEventListener("visibilitychange", changed);
    return () => {
      document.removeEventListener("visibilitychange", changed);
      stop();
    };
  }, [active]);
}
