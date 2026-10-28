import { Actions, DockLocation, Model, TabNode, TabSetNode, type Action, type IJsonModel, type IJsonTabNode } from "flexlayout-react";
import { isAppPath, pathnameOf } from "../workspaceAddress";
import type { AppPath, TabId } from "../workspaceTypes";

/**
 * The tab layout (F90, WA-10): FlexLayout's model holds the groups, splits, order and
 * selection, and is the one owner of that state. DMW keeps only what is its own in each
 * tab: the route it shows and when it opened. This file and `TabLayoutView.tsx` are the
 * only code that knows the library.
 */
export interface TabPlace {
  readonly route: AppPath;
  /** When the tab opened, in ms: a section click focuses the newest tab of its kind (Q3). */
  readonly opened: number;
  /** What the page calls itself (`useTabTitle`), kept so a restored tab is named before it shows. */
  readonly title?: string;
}

const LAYOUT_SETTINGS: IJsonModel["global"] = {
  tabEnableRename: false,
  tabEnablePopout: false,
  tabEnableFloat: false,
  tabSetEnableTabGroups: false,
  tabSetMinWidth: 280,
  tabSetMinHeight: 160,
};

/** A tab's name is its page's title, or its route until the page names itself; `TabLayoutView` words a route. */
function tabJson(id: TabId, route: AppPath, opened: number): IJsonTabNode {
  const config: TabPlace = { route, opened };
  return { type: "tab", id, name: route, component: "page", config };
}

export function newTabId(): TabId {
  return `tab-${crypto.randomUUID()}`;
}

/** One group with one tab on `route`. */
export function freshLayout(route: AppPath, now: number = Date.now()): Model {
  return Model.fromJson({
    global: LAYOUT_SETTINGS,
    layout: { type: "row", children: [{ type: "tabset", active: true, children: [tabJson(newTabId(), route, now)] }] },
  });
}

/** A saved layout, or `null` when it can't be read: then the app starts fresh, never blocked. */
export function restoredLayout(saved: unknown): Model | null {
  try {
    const model = Model.fromJson({ ...(saved as IJsonModel), global: LAYOUT_SETTINGS });
    const tabs = tabsOf(model);
    return tabs.length > 0 && tabs.every((tab) => tabPlace(tab) !== null) ? model : null;
  } catch {
    return null;
  }
}

export function tabPlace(tab: TabNode): TabPlace | null {
  const config: unknown = tab.getConfig();
  if (typeof config !== "object" || config === null) return null;
  const { route, opened, title } = config as Partial<TabPlace>;
  if (typeof route !== "string" || !isAppPath(route) || typeof opened !== "number") return null;
  return typeof title === "string" ? { route, opened, title } : { route, opened };
}

/** The tabs in layout order: groups left to right, top to bottom, each group's tabs in strip order. */
export function tabsOf(model: Model): TabNode[] {
  const tabs: TabNode[] = [];
  model.visitNodes((node) => { if (node instanceof TabNode) tabs.push(node); });
  return tabs;
}

function groupsOf(model: Model): TabSetNode[] {
  const groups: TabSetNode[] = [];
  model.visitNodes((node) => { if (node instanceof TabSetNode) groups.push(node); });
  return groups;
}

export function tabById(model: Model, id: TabId | null | undefined): TabNode | null {
  const node = id == null ? undefined : model.getNodeById(id);
  return node instanceof TabNode ? node : null;
}

function activeGroup(model: Model): TabSetNode | null {
  return model.getActiveTabset() ?? model.getFirstTabSet() ?? null;
}

/** The tab the user works in: the active group's selected tab. */
export function activeTab(model: Model): TabNode | null {
  const selected = activeGroup(model)?.getSelectedNode();
  return selected instanceof TabNode ? selected : null;
}

function groupOf(tab: TabNode): TabSetNode | null {
  const parent = tab.getParent();
  return parent instanceof TabSetNode ? parent : null;
}

export function addTab(group: TabSetNode, route: AppPath): { readonly id: TabId; readonly action: Action } {
  const id = newTabId();
  return { id, action: Actions.addTab(tabJson(id, route, Date.now()), group.getId(), DockLocation.CENTER, -1, true) };
}

/** A tab on `route` in the group of `tab`. */
export function addTabNextTo(model: Model, tab: TabNode, route: AppPath): { readonly id: TabId; readonly action: Action } | null {
  const group = groupOf(tab) ?? activeGroup(model);
  return group === null ? null : addTab(group, route);
}

/** A tab on `route` in the active group; the first group when none is active. */
export function addTabToActiveGroup(model: Model, route: AppPath): { readonly id: TabId; readonly action: Action } | null {
  const group = activeGroup(model);
  return group === null ? null : addTab(group, route);
}

/**
 * Shows `route` beside `from`, in the next group in layout order (else the one before),
 * creating one to the right if there is none; a tab there already on it is focused. The
 * caller's tab stays the one worked in, as WA-10's second pane did: one action, so one change.
 */
export function showBeside(model: Model, from: TabNode, route: AppPath): Action | null {
  const fromGroup = groupOf(from);
  const groups = groupsOf(model);
  const anchor = fromGroup ?? groups[0];
  if (anchor === undefined) return null;
  const open = tabsOf(model).find((tab) => groupOf(tab) !== anchor && tabPlace(tab)?.route === route);
  const index = groups.indexOf(anchor);
  const target = groups[index + 1] ?? (index > 0 ? groups[index - 1] : undefined);
  const id = newTabId();
  const shown =
    open !== undefined ? Actions.selectTab(open.getId())
    : target !== undefined ? Actions.addTab(tabJson(id, route, Date.now()), target.getId(), DockLocation.CENTER, -1, true)
    : Actions.addTab(tabJson(id, route, Date.now()), anchor.getId(), DockLocation.RIGHT, -1, true);
  return Actions.group([shown, Actions.setActiveTabset(anchor.getId())]);
}

/** The tab showing exactly `route`, the active one first. */
export function tabShowing(model: Model, route: AppPath): TabNode | null {
  const active = activeTab(model);
  if (active !== null && tabPlace(active)?.route === route) return active;
  return tabsOf(model).find((tab) => tabPlace(tab)?.route === route) ?? null;
}

/** The newest open tab whose route `matches` (Q3). */
export function newestTab(model: Model, matches: (route: AppPath) => boolean): TabNode | null {
  let newest: { tab: TabNode; opened: number } | null = null;
  for (const tab of tabsOf(model)) {
    const place = tabPlace(tab);
    if (place !== null && matches(place.route) && (newest === null || place.opened > newest.opened)) {
      newest = { tab, opened: place.opened };
    }
  }
  return newest?.tab ?? null;
}

/** The tab now shows `route`; its title stays while the page stays, only its query or fragment moved. */
export function movedTo(tab: TabNode, route: AppPath): Action {
  const place = tabPlace(tab);
  const samePage = place !== null && pathnameOf(place.route) === pathnameOf(route);
  const config: TabPlace = { route, opened: place?.opened ?? Date.now(), ...(samePage && place.title !== undefined ? { title: place.title } : {}) };
  return Actions.updateNodeAttributes(tab.getId(), { config, name: config.title ?? route });
}

export function titled(tab: TabNode, title: string | null): Action | null {
  const place = tabPlace(tab);
  if (place === null || (place.title ?? null) === title) return null;
  const config: TabPlace = { route: place.route, opened: place.opened, ...(title === null ? {} : { title }) };
  return Actions.updateNodeAttributes(tab.getId(), { config, name: title ?? place.route });
}

export const selectTab = (id: TabId): Action => Actions.selectTab(id);
export const deleteTab = (id: TabId): Action => Actions.deleteTab(id);

/** The tab a close action is about, or `null` for any other action. */
export function closedTabOf(action: Action): TabId | null {
  return action.type === Actions.DELETE_TAB && typeof action.data["node"] === "string" ? action.data["node"] : null;
}

/** Narrow screens show one group, the active one, at full width (WA-10). */
export function oneGroupShown(model: Model, narrow: boolean): Action | null {
  const maximized = model.getMaximizedTabset();
  const group = activeGroup(model);
  if (narrow && group !== null && maximized !== group && groupsOf(model).length > 1) return Actions.maximizeToggle(group.getId());
  if (!narrow && maximized !== undefined) return Actions.maximizeToggle(maximized.getId());
  return null;
}

export type { Model as TabLayoutModel } from "flexlayout-react";
