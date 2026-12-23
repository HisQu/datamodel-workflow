import { useEffect, useState } from "react";

/** The time now, read again every `milliseconds`, for a display that counts (elapsed seconds, say). */
export function useNow(milliseconds: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => {
      setNow(Date.now());
    }, milliseconds);
    return () => {
      window.clearInterval(timer);
    };
  }, [milliseconds]);
  return now;
}

/** `true` from the first render until `milliseconds` have passed, then `false` for good. */
export function useWithin(milliseconds: number): boolean {
  const [within, setWithin] = useState(true);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setWithin(false);
    }, milliseconds);
    return () => {
      window.clearTimeout(timer);
    };
  }, [milliseconds]);
  return within;
}
