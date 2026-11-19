import { createPath, type Location } from "react-router";
import { readThread } from "../../api/threads/threadsApi";
import { placeSavedRoute, subjectRoute, translateLegacyLink } from "./legacyLinks";
import { readRecentlyClosed, type ClosedTab } from "./recentlyClosed";
import { addTabToActiveGroup, freshLayout, placeSavedTabs, restoredLayout, selectTab, tabShowing, type TabLayoutModel } from "./tabs/tabLayout";
import { canonicalAddress } from "./workspaceAddress";
import type { AppPath } from "./workspaceTypes";

/** The second route of an old split or `beside` link, opened beside once on start. */
export type PendingSide = AppPath | { readonly subjectOfThread: string } | null;

/** The workspace as it starts in a window: its layout, its recently closed tabs and an old link's second page. */
export interface WorkspaceStart {
  readonly model: TabLayoutModel;
  readonly recentlyClosed: readonly ClosedTab[];
  readonly pendingSide: PendingSide;
}

/**
 * The layout the person saved (`saved`), with the window's address opened as a tab in it, or
 * a fresh one on that address. A tab already on it is focused. Tabs and recently closed tabs
 * saved before Q-37 open in `lastProject`, the project they showed, or find their thing's own
 * (`placeSavedRoute`).
 */
export function startWorkspace(location: Location, saved: string | null, lastProject: string | null): WorkspaceStart {
  const { pathname, search, hash } = location;
  const legacy = translateLegacyLink({ pathname, search, hash });
  const start = canonicalAddress(legacy?.main ?? createPath({ pathname, search, hash }));
  let pendingSide: PendingSide = null;
  if (legacy?.kind === "pair" && legacy.side !== null) pendingSide = legacy.side;
  if (legacy?.kind === "subjectOfThread") pendingSide = { subjectOfThread: legacy.threadId };

  const restored = restoredLayout(saved);
  if (restored === null) return { model: freshLayout(start), recentlyClosed: [], pendingSide };
  const place = (route: AppPath) => placeSavedRoute(lastProject, route);
  const placed = placeSavedTabs(restored, place);
  const open = tabShowing(restored, placed.get(start) ?? start);
  if (open !== null) {
    restored.doAction(selectTab(open.getId()));
  } else {
    const added = addTabToActiveGroup(restored, start);
    if (added !== null) restored.doAction(added.action);
  }
  const recentlyClosed = readRecentlyClosed(saved).map((closed) => ({ ...closed, route: place(closed.route) }));
  return { model: restored, recentlyClosed, pendingSide };
}

/** Opens an old link's second page beside, through `openBeside`; the old `?beside=source` names a Run's subject, which only the server knows. */
export function openPendingSide(side: PendingSide, openBeside: (route: AppPath) => void, stillAttached: () => boolean): void {
  if (side === null) return;
  if (typeof side === "string") {
    openBeside(side);
    return;
  }
  readThread(side.subjectOfThread).then(
    (thread) => {
      const route = subjectRoute(thread.bindings.subject);
      if (route !== null && stillAttached()) openBeside(route);
    },
    () => undefined,
  );
}
