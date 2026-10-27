import { SIDEBAR_LAYOUTS, type SidebarLayout } from "./sidebarLayoutPreference";
import { isAppPath } from "./workspaceAddress";
import type { AppPath } from "./workspaceTypes";

/**
 * The bridge between the main window and the second pane, which is this app in a
 * same-origin frame (WA-10). The frame renders no top bar: it reports its route and that it
 * was worked in, and sends the workspace commands its pages give; the main window sends it
 * where to go and the settings it follows. Both ends check the origin and the source window.
 */
export const SIDE_PANE_FRAME_NAME = "dmw-side-page";

/** The settings the second pane follows; it has no controls for them. */
export interface PaneSettings {
  readonly projectId: string | null;
  readonly language: string;
  readonly theme: string;
  readonly sidebarLayout: SidebarLayout;
  /** Whether this pane is the one last worked in. */
  readonly active: boolean;
}

/** The settings the second pane's own pages may change: the main window's owners take them over. */
export type PanePreferences = Pick<PaneSettings, "projectId" | "language" | "theme">;

/**
 * What removes or replaces the second pane's page: its draft guard is asked first. `close`
 * keeps the main pane; `keepSide` closes the split and moves the second pane's route into
 * the main pane (F53).
 */
export type LeaveRequest = "close" | "keepSide" | "swap";

const isLeaveRequest = (value: unknown): value is LeaveRequest => value === "close" || value === "keepSide" || value === "swap";

/** From the second pane to the main window. */
export type SidePaneMessage =
  | { readonly type: "dmw.pane.location"; readonly path: AppPath }
  | { readonly type: "dmw.pane.activated" }
  /** `open(route, beside)` or `split.open(route)` from the second pane: the main pane shows `route`. */
  | { readonly type: "dmw.pane.openBeside"; readonly route: AppPath }
  | { readonly type: "dmw.pane.close" }
  | { readonly type: "dmw.pane.swap" }
  /** A page in the second pane changed a setting, such as the theme in Personal preferences. */
  | { readonly type: "dmw.pane.preferences"; readonly preferences: PanePreferences }
  /** The second pane's draft guard let it go: no unsaved draft, or the user chose. */
  | { readonly type: "dmw.pane.leaveConfirmed"; readonly request: LeaveRequest };

/** From the main window to the second pane. */
export type MainPaneMessage =
  | { readonly type: "dmw.pane.navigate"; readonly path: AppPath }
  | { readonly type: "dmw.pane.settings"; readonly settings: PaneSettings }
  | { readonly type: "dmw.pane.confirmLeave"; readonly request: LeaveRequest };

/** Whether this window is the split view's second pane. */
export function isSidePane(): boolean {
  return window.name === SIDE_PANE_FRAME_NAME && window.parent !== window;
}

type Fields = Partial<Record<string, unknown>>;

function fieldsOf(data: unknown): Fields | null {
  return typeof data === "object" && data !== null ? data : null;
}

const appPathOf = (value: unknown): AppPath | null => (typeof value === "string" && isAppPath(value) ? value : null);

/** A message from the second pane, or `null` for anything else. */
export function readSidePaneMessage(data: unknown): SidePaneMessage | null {
  const message = fieldsOf(data);
  switch (message?.["type"]) {
    case "dmw.pane.location": {
      const path = appPathOf(message["path"]);
      return path === null ? null : { type: "dmw.pane.location", path };
    }
    case "dmw.pane.openBeside": {
      const route = appPathOf(message["route"]);
      return route === null ? null : { type: "dmw.pane.openBeside", route };
    }
    case "dmw.pane.activated":
    case "dmw.pane.close":
    case "dmw.pane.swap":
      return { type: message["type"] };
    case "dmw.pane.preferences": {
      const preferences = readPreferences(fieldsOf(message["preferences"]));
      return preferences === null ? null : { type: "dmw.pane.preferences", preferences };
    }
    case "dmw.pane.leaveConfirmed": {
      const request = message["request"];
      return isLeaveRequest(request) ? { type: "dmw.pane.leaveConfirmed", request } : null;
    }
    default:
      return null;
  }
}

/** A message from the main window, or `null` for anything else. */
export function readMainPaneMessage(data: unknown): MainPaneMessage | null {
  const message = fieldsOf(data);
  if (message?.["type"] === "dmw.pane.confirmLeave") {
    const request = message["request"];
    return isLeaveRequest(request) ? { type: "dmw.pane.confirmLeave", request } : null;
  }
  if (message?.["type"] === "dmw.pane.navigate") {
    const path = appPathOf(message["path"]);
    return path === null ? null : { type: "dmw.pane.navigate", path };
  }
  const settings = fieldsOf(message?.["settings"]);
  if (message?.["type"] !== "dmw.pane.settings" || settings === null) {
    return null;
  }
  const preferences = readPreferences(settings);
  const layout = SIDEBAR_LAYOUTS.find((candidate) => candidate === settings["sidebarLayout"]);
  const active = settings["active"];
  if (preferences === null || layout === undefined || typeof active !== "boolean") {
    return null;
  }
  return { type: "dmw.pane.settings", settings: { ...preferences, sidebarLayout: layout, active } };
}

function readPreferences(fields: Fields | null): PanePreferences | null {
  if (fields === null) {
    return null;
  }
  const { projectId, language, theme } = fields;
  if ((projectId !== null && typeof projectId !== "string") || typeof language !== "string" || typeof theme !== "string") {
    return null;
  }
  return { projectId, language, theme };
}
