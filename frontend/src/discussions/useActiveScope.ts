import { useLayoutEffect, useRef } from "react";

/** Components using this guard must be keyed by owner, thread, and exact result. */
export function useActiveScope() {
  const active = useRef(true);
  useLayoutEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  return active;
}
