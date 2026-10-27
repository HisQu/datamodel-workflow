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

/** From the second pane to the main window. */
export type SidePaneMessage =
  | { readonly type: "dmw.pane.location"; readonly path: AppPath }
  | { readonly type: "dmw.pane.activated" }
  /** `open(route, beside)` or `split.open(route)` from the second pane: the main pane shows `route`. */
  | { readonly type: "dmw.pane.openBeside"; readonly route: AppPath }
  | { readonly type: "dmw.pane.close" }
  | { readonly type: "dmw.pane.swap" };

/** From the main window to the second pane. */
export type MainPaneMessage =
  | { readonly type: "dmw.pane.navigate"; readonly path: AppPath }
  | { readonly type: "dmw.pane.settings"; readonly settings: PaneSettings };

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
    default:
      return null;
  }
}

/** A message from the main window, or `null` for anything else. */
export function readMainPaneMessage(data: unknown): MainPaneMessage | null {
  const message = fieldsOf(data);
  if (message?.["type"] === "dmw.pane.navigate") {
    const path = appPathOf(message["path"]);
    return path === null ? null : { type: "dmw.pane.navigate", path };
  }
  const settings = fieldsOf(message?.["settings"]);
  if (message?.["type"] !== "dmw.pane.settings" || settings === null) {
    return null;
  }
  const { projectId, language, theme, sidebarLayout, active } = settings;
  const layout = SIDEBAR_LAYOUTS.find((candidate) => candidate === sidebarLayout);
  if ((projectId !== null && typeof projectId !== "string") || typeof language !== "string" || typeof theme !== "string" || layout === undefined || typeof active !== "boolean") {
    return null;
  }
  return { type: "dmw.pane.settings", settings: { projectId, language, theme, sidebarLayout: layout, active } };
}
