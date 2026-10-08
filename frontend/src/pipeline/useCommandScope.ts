import useRequestScope, { type RequestTicket } from "../hooks/useRequestScope";

export type Ticket = RequestTicket;
export interface Captured<T> { ticket: Ticket; command: T }

/** Freeze each command alongside the shared lifecycle ticket. */
export default function useCommandScope(signature: string) {
  const scope = useRequestScope(signature);
  return {
    capture<T>(command: T): Captured<T> {
      return { ticket: scope.capture(), command: structuredClone(command) };
    },
    current: scope.accepts,
    invalidate: scope.invalidate,
  };
}
