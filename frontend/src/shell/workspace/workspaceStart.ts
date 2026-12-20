import { createPath, type Location } from "react-router";
import { readThread } from "../../api/threads/threadsApi";
import { subjectRoute, translateLegacyLink } from "./legacyLinks";
import { readRecentlyClosed, type ClosedTab } from "./recentlyClosed";
import {
  addTabToActiveGroup,
  freshLayout,
  restoredLayout,
  selectTab,
  tabOnPlace,
  type TabLayoutModel,
} from "./tabs/tabLayout";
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
 * a fresh one on that address. A tab already on it is focused, also for an address that names
 * no project, in `lastProject` (`tabOnPlace`). A tab or recently closed tab
 * saved before Q-37 keeps its address: shown, its page finds its project as an old link's
 * does (`PlaceGate`), and the layout keeps the address it opened.
 */
export function startWorkspace(
  location: Location,
  saved: string | null,
  lastProject: string | null = null,
): WorkspaceStart {
  const { pathname, search, hash } = location;
  const legacy = translateLegacyLink({ pathname, search, hash });
  const start = canonicalAddress(legacy?.main ?? createPath({ pathname, search, hash }));
  let pendingSide: PendingSide = null;
  if (legacy?.kind === "pair" && legacy.side !== null) pendingSide = legacy.side;
  if (legacy?.kind === "subjectOfThread") pendingSide = { subjectOfThread: legacy.threadId };

  const restored = restoredLayout(saved);
  if (restored === null) return { model: freshLayout(start), recentlyClosed: [], pendingSide };
  const open = tabOnPlace(restored, start, lastProject);
  if (open !== null) {
    restored.doAction(selectTab(open.getId()));
  } else {
    const added = addTabToActiveGroup(restored, start);
    if (added !== null) restored.doAction(added.action);
  }
  return { model: restored, recentlyClosed: readRecentlyClosed(saved), pendingSide };
}

/** Opens an old link's second page beside, through `openBeside`; the old `?beside=source` names a Run's subject, which only the server knows. */
export function openPendingSide(
  side: PendingSide,
  openBeside: (route: AppPath) => void,
  stillAttached: () => boolean,
): void {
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
