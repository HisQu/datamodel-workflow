import { useLayoutEffect, useRef } from "react";

export interface Ticket { generation: number; signature: string }
export interface Captured<T> { ticket: Ticket; command: T }

/** A generation also rejects A -> B -> A changes and replies after unmount. */
export default function useCommandScope(signature: string) {
  const state = useRef({ signature, generation: 0, active: true });
  if (state.current.signature !== signature) {
    state.current.signature = signature;
    state.current.generation += 1;
  }
  useLayoutEffect(() => {
    const current = state.current;
    current.active = true;
    return () => { current.active = false; current.generation += 1; };
  }, []);
  return {
    capture<T>(command: T): Captured<T> {
      return { ticket: { generation: state.current.generation, signature: state.current.signature },
        command: structuredClone(command) };
    },
    current(ticket: Ticket) {
      return state.current.active && ticket.generation === state.current.generation && ticket.signature === state.current.signature;
    },
    invalidate() { state.current.generation += 1; },
  };
}
