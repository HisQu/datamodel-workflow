import { isTypingTarget } from "../../../ui/typingTarget";

/**
 * Where following keeps the view: the pane's end, which shows the steps below the log (`paneEnd`); the log's newest
 * entry, above a step that waits (`newestEntry`); or nowhere, while that step holds the view (`held`).
 */
export type LogFollowPlace = "paneEnd" | "newestEntry" | "held";

/**
 * Whether the Run's log keeps its pane's end in view, as T3 Code's chat does (Johannes, 12 Nov 13:56-14:08: "same
 * behaviour as t3 code!"; HisQu/datamodel-workflow#204; docs/components/curation-ui.md, "Following the log's end").
 * Only the reader ends following: a move up that the log's growth didn't cause releases it at once, before new output
 * can pull the view back. Coming back to the end after leaving it resumes following, as does asking for the end. A
 * move up that stays at the end releases until the view leaves the end and comes back, so a nudge doesn't re-arm.
 */
export type LogFollow = { readonly mode: "following" } | { readonly mode: "released"; readonly atEnd: boolean };

/**
 * The reader moved the view up, or down past the log's end into a waiting step below it (Sol r2), asked for the end, or
 * the view reached or left the end.
 */
export type LogFollowEvent = "movedUp" | "movedPastEnd" | "followEnd" | "reachedEnd" | "leftEnd";

export const FOLLOWING: LogFollow = { mode: "following" };

export function nextLogFollow(follow: LogFollow, event: LogFollowEvent): LogFollow {
  switch (event) {
    case "movedUp":
    case "movedPastEnd":
      return follow.mode === "released" ? follow : { mode: "released", atEnd: true };
    case "followEnd":
      return FOLLOWING;
    case "reachedEnd":
      return follow.mode === "released" && !follow.atEnd ? FOLLOWING : follow;
    case "leftEnd":
      // While following, new output leaves the end until the log has followed it: that is no reason to stop.
      return follow.mode === "released" && follow.atEnd ? { mode: "released", atEnd: false } : follow;
  }
}

/** Within this many pixels of its end, the pane is at its end (T3 Code's band). */
const END_BAND_PX = 40;

export function atEndOf(pane: HTMLElement): boolean {
  return pane.scrollHeight - pane.clientHeight - pane.scrollTop <= END_BAND_PX;
}

/**
 * How far the log's end marker `end` lies below the bottom of what shows above the message box (`cover` px high): above a
 * waiting step that is the end following keeps, not the pane's end below the step (Sol r1 P2-3, r2). Negative: the
 * reader is below the log's end, in the step. `null` without the marker.
 */
function logEndOffset(pane: HTMLElement, end: HTMLElement | null, cover: number): number | null {
  return end === null ? null : end.getBoundingClientRect().bottom - (pane.getBoundingClientRect().bottom - cover);
}

/** Whether the view is at the end following keeps, within T3 Code's band: the pane's own, or the log's (`logEndOffset`). */
export function atFollowedEnd(
  pane: HTMLElement,
  end: HTMLElement | null,
  place: LogFollowPlace,
  cover: number,
): boolean {
  if (place !== "newestEntry") return atEndOf(pane);
  const offset = logEndOffset(pane, end, cover);
  return offset !== null && Math.abs(offset) <= END_BAND_PX;
}

/** Whether the reader moved down past the log's end into the waiting step below it, which ends following there. */
export function pastLogEnd(pane: HTMLElement, end: HTMLElement | null, place: LogFollowPlace, cover: number): boolean {
  const offset = place === "newestEntry" ? logEndOffset(pane, end, cover) : null;
  return offset !== null && offset < -END_BAND_PX;
}

/** Where a pane is scrolled to, how tall its content is, and how much of it shows. */
export interface PaneSpot {
  readonly top: number;
  readonly height: number;
  readonly view: number;
}

export function spotOf(pane: HTMLElement): PaneSpot {
  return { top: pane.scrollTop, height: pane.scrollHeight, view: pane.clientHeight };
}

/**
 * Whether the view moved up since `before`, and the spot to compare the next one with. Content that shrinks pulls the
 * view up to its new end by itself; a view above that end moved by someone's hand, also while content shrank. A slow
 * move under a pixel at a time adds up.
 */
export function readMove(before: PaneSpot, now: PaneSpot): { readonly up: boolean; readonly spot: PaneSpot } {
  const pulledToEnd = now.height < before.height && now.top >= now.height - now.view - 1;
  if (pulledToEnd || now.top >= before.top) return { up: false, spot: now };
  if (now.top < before.top - 1) return { up: true, spot: now };
  return { up: false, spot: { ...now, top: before.top } };
}

const UP_KEYS = new Set(["PageUp", "Home", "ArrowUp"]);

/**
 * Whether an input is the reader starting to move the view up, heard as it happens: a wheel or an Up, PageUp or Home
 * key, unless a box inside the pane takes it because it can still scroll up itself, or the key is typed into a field.
 */
export function startsMoveUp(event: Event, pane: HTMLElement): boolean {
  const up =
    event instanceof WheelEvent
      ? event.deltaY < 0 && !event.ctrlKey
      : event instanceof KeyboardEvent &&
        UP_KEYS.has(event.key) &&
        !event.altKey &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.shiftKey;
  if (!up || pane.scrollTop <= 0 || isTypingTarget(event.target)) return false;
  for (
    let node = event.target instanceof HTMLElement ? event.target : null;
    node !== null && node !== pane;
    node = node.parentElement
  ) {
    if (node.scrollTop > 0) return false;
  }
  return true;
}
