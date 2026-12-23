import { useEffect } from "react";

/**
 * Polling around `useLoad`: call its `refresh` every `milliseconds` while the page is visible;
 * `null` stops, such as once the awaited state has settled. The caller keeps the condition.
 */
export function useRefreshWhileVisible(refresh: () => void, milliseconds: number | null): void {
  useEffect(() => {
    if (milliseconds === null) return undefined;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") refresh();
    }, milliseconds);
    return () => {
      window.clearInterval(timer);
    };
  }, [refresh, milliseconds]);
}
