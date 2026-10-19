/**
 * "The list of Threads changed here": a Thread was started, forked or closed in this tab,
 * so the list is read again while the live socket's project feed is not current
 * (`useProjectThreads`); while it is, the feed brings the change.
 */
const listeners = new Set<() => void>();

export function notifyThreadListChanged(): void {
  for (const listener of listeners) {
    listener();
  }
}

export function onThreadListChanged(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
