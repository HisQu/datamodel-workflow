/**
 * "Something changed here": one place made a change, and lists elsewhere on the page that
 * show it read again, without either knowing where the other is.
 */
export interface ChangeSignal {
  readonly notify: () => void;
  /** Returns the unsubscribe function, for a `useEffect` cleanup. */
  readonly subscribe: (listener: () => void) => () => void;
}

export function createChangeSignal(): ChangeSignal {
  const listeners = new Set<() => void>();
  return {
    notify: () => {
      for (const listener of listeners) listener();
    },
    subscribe: (listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
  };
}
