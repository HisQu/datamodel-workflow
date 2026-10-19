/**
 * "The list of Threads changed here": a Thread was started, forked or closed in this tab,
 * so the sidebar reads the list again. The server pushes no project-wide Thread events, so
 * the sidebar also reads it again when the window gets the focus back.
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
