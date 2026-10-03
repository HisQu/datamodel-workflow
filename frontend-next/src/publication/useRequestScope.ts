import { useLayoutEffect, useRef } from "react";

/** Scope changes revoke callbacks before effects run, including account switches. */
export function useRequestScope(identity: string) {
  const current = useRef(identity);
  current.current = identity;
  const epoch = useRef(0);
  useLayoutEffect(() => {
    epoch.current += 1;
    return () => { epoch.current += 1; };
  }, [identity]);
  return {
    capture: () => ({ identity, epoch: epoch.current }),
    accepts: (ticket: { identity: string; epoch: number }) => current.current === ticket.identity && epoch.current === ticket.epoch,
  };
}
