import { isAppPath } from "../workspace/workspaceAddress";

/**
 * The side page of the split view is this app in a same-origin frame (web-app.md WA-2). The
 * frame's name tells the app inside that it is the side page; it tells the main page its
 * path with one kind of message.
 */
export const SIDE_PANE_FRAME_NAME = "dmw-side-page";

const LOCATION_MESSAGE_TYPE = "dmw.sidePage.location";

interface SidePaneLocationMessage {
  readonly type: typeof LOCATION_MESSAGE_TYPE;
  readonly path: string;
}

/** Whether this window is the split view's side page. */
export function isSidePane(): boolean {
  return window.name === SIDE_PANE_FRAME_NAME && window.parent !== window;
}

export function sidePaneLocationMessage(path: string): SidePaneLocationMessage {
  return { type: LOCATION_MESSAGE_TYPE, path };
}

/** The path a side page reported, or `null` for any other message. */
export function reportedSidePath(data: unknown): string | null {
  if (typeof data !== "object" || data === null) {
    return null;
  }
  const message = data as Partial<Record<keyof SidePaneLocationMessage, unknown>>;
  return message.type === LOCATION_MESSAGE_TYPE && typeof message.path === "string" && isAppPath(message.path) ? message.path : null;
}
