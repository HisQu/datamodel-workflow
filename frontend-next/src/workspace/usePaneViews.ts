import { useCallback, useLayoutEffect, useRef, useState } from "react";
import type { Selection, Side } from "./navigation";

type View = Selection["view"];
type VisitedViews = Record<Side, Partial<Record<View, Selection>>>;
type ViewEntry = { selection: Selection; mountKey: string; contextEpoch: number };
type MountedViews = Record<Side, Partial<Record<View, ViewEntry>>>;
export interface PaneViewScope {
  ownerId?: string;
  projectId: string;
  branch: string;
  /** Active thread; following selections expire when it changes. */
  contextId?: string;
}

function emptyViews(): MountedViews {
  return { left: {}, right: {} };
}

function pinnedViews(views: MountedViews): MountedViews {
  const retained = emptyViews();
  for (const side of ["left", "right"] as const) {
    for (const entry of Object.values(views[side])) {
      if (entry.selection.pinned) retained[side][entry.selection.view] = entry;
    }
  }
  return retained;
}

/** Session-local tab memory. Navigation, back history and persistence stay in Workspace. */
export function usePaneViews({ ownerId, projectId, branch, contextId }: PaneViewScope) {
  const scopeKey = JSON.stringify([ownerId ?? null, projectId, branch]);
  const currentScope = useRef({ key: scopeKey, epoch: 0 });
  if (currentScope.current.key !== scopeKey) currentScope.current = { key: scopeKey, epoch: currentScope.current.epoch + 1 };
  const scopeEpoch = currentScope.current.epoch;
  const currentContext = useRef({ id: contextId, epoch: 0 });
  if (currentContext.current.id !== contextId) currentContext.current = { id: contextId, epoch: currentContext.current.epoch + 1 };
  const contextEpoch = currentContext.current.epoch;
  const mounted = useRef(true);
  useLayoutEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  const [state, setState] = useState<{ scopeKey: string; contextId?: string; visited: MountedViews }>(() => ({ scopeKey, contextId, visited: emptyViews() }));
  // A scope transition exposes no old selections even before layout effects run.
  const entries = state.scopeKey !== scopeKey || !ownerId ? emptyViews()
    : state.contextId === contextId ? state.visited : pinnedViews(state.visited);
  const visited: VisitedViews = {
    left: Object.fromEntries(Object.entries(entries.left).map(([view, entry]) => [view, entry.selection])),
    right: Object.fromEntries(Object.entries(entries.right).map(([view, entry]) => [view, entry.selection])),
  };
  useLayoutEffect(() => {
    setState(previous => previous.scopeKey !== scopeKey ? { scopeKey, contextId, visited: emptyViews() }
      : previous.contextId === contextId ? previous : { scopeKey, contextId, visited: pinnedViews(previous.visited) });
  }, [scopeKey, contextId]);

  const remember = useCallback((side: Side, selection: Selection) => {
    if (!mounted.current || !ownerId || currentScope.current.epoch !== scopeEpoch || (!selection.pinned && currentContext.current.epoch !== contextEpoch)) return;
    const captured = structuredClone(selection);
    setState(previous => {
      // Ignore callbacks queued by a view from a previous account/project/branch.
      if (!mounted.current || currentScope.current.epoch !== scopeEpoch || (!captured.pinned && currentContext.current.epoch !== contextEpoch)) return previous;
      const views = previous.scopeKey !== scopeKey ? emptyViews()
        : previous.contextId === currentContext.current.id ? previous.visited : pinnedViews(previous.visited);
      const existing = views[side][captured.view];
      if (JSON.stringify(existing?.selection) === JSON.stringify(captured)) return previous;
      // Pinning changes follow behaviour, not the identity of the mounted form.
      // Unpinning after a thread change starts a new following view.
      const retainMount = existing && (captured.pinned || existing.contextEpoch === currentContext.current.epoch);
      const entry: ViewEntry = {
        selection: captured,
        mountKey: retainMount ? existing.mountKey : `${scopeKey}:${scopeEpoch}:${side}:${captured.view}:${currentContext.current.epoch}`,
        contextEpoch: retainMount ? existing.contextEpoch : currentContext.current.epoch,
      };
      return { scopeKey, contextId: currentContext.current.id, visited: { ...views, [side]: { ...views[side], [captured.view]: entry } } };
    });
  }, [ownerId, scopeKey, scopeEpoch, contextEpoch]);

  /** Pass the current resolved selection so following views retain their exact context. */
  const switchView = (side: Side, view: View, current?: Selection): Selection | undefined => {
    if (!mounted.current || !ownerId || currentScope.current.epoch !== scopeEpoch || currentContext.current.epoch !== contextEpoch) return;
    const restored = structuredClone(current?.view === view ? current : visited[side][view] ?? { view });
    if (current) remember(side, current);
    remember(side, restored);
    return restored;
  };

  const mountKey = (side: Side, view: View) => entries[side][view]?.mountKey ?? `${scopeKey}:${scopeEpoch}:${side}:${view}:${contextEpoch}`;
  return { scopeKey, contextId, visited: visited as Readonly<Record<Side, Readonly<Partial<Record<View, Selection>>>>>, remember, switchView, mountKey };
}
