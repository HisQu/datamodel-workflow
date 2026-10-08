import { useLayoutEffect, useRef } from "react";

export interface RequestTicket { identity: string; epoch: number }

/** Revoke callbacks on scope changes, including A -> B -> A and unmount. */
export default function useRequestScope(identity: string) {
  const state = useRef({ identity, epoch: 0, active: true });
  if (state.current.identity !== identity) {
    state.current.identity = identity; state.current.epoch += 1;
  }
  useLayoutEffect(() => {
    const current = state.current; current.active = true;
    return () => { current.active = false; current.epoch += 1; };
  }, []);
  return {
    capture: (): RequestTicket => ({ identity: state.current.identity, epoch: state.current.epoch }),
    accepts: (ticket: RequestTicket) => state.current.active
      && state.current.identity === ticket.identity && state.current.epoch === ticket.epoch,
    invalidate: () => { state.current.epoch += 1; },
  };
}
