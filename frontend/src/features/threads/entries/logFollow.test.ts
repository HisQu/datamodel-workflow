// @vitest-environment happy-dom
// Spec: the Run's log follows its end as T3 Code's chat does (Johannes, 12 Nov 13:56-14:08: "same behaviour as t3
// code!"; HisQu/datamodel-workflow#204): only the reader ends following, never the log's growth; coming back to the end
// after leaving it, or asking for the end, resumes it (T3 Code timelineViewport.ts, timelineScrollTarget.ts).
import { expect, it } from "vitest";
import { pressInEditor } from "../../../ui/content/source/monaco/editorInput.test.fixture";
import {
  atFollowedEnd,
  FOLLOWING,
  pastLogEnd,
  nextLogFollow,
  readMove,
  startsMoveUp,
  type LogFollow,
  type LogFollowEvent,
} from "./logFollow";

const after = (events: readonly LogFollowEvent[], from: LogFollow = FOLLOWING) => events.reduce(nextLogFollow, from);

it("ends following only when the reader moves up, not when output leaves the end", () => {
  expect(after(["leftEnd", "leftEnd"])).toEqual(FOLLOWING);
  expect(after(["movedUp"]).mode).toBe("released");
});

it("follows again once the reader has left the end and comes back, or asks for the end", () => {
  expect(after(["movedUp", "leftEnd", "reachedEnd"])).toEqual(FOLLOWING);
  expect(after(["movedUp", "leftEnd", "followEnd"])).toEqual(FOLLOWING);
});

it("keeps a nudge up that stays at the end released until the view leaves the end and returns", () => {
  expect(after(["movedUp", "reachedEnd"]).mode).toBe("released");
  expect(after(["movedUp", "reachedEnd", "leftEnd", "reachedEnd"])).toEqual(FOLLOWING);
});

it("counts a move up, a slow one too, and one while content shrank, but not the pull of content that shrank", () => {
  const at = (top: number, height: number) => ({ top, height, view: 400 });
  expect(readMove(at(500, 900), at(440, 960)).up).toBe(true);
  expect(readMove(at(500, 900), at(440, 840)).up).toBe(false);
  expect(readMove(at(500, 900), at(300, 840)).up).toBe(true);
  const slow = readMove(at(500, 900), at(499.5, 900));
  expect(slow.up).toBe(false);
  expect(readMove(slow.spot, at(498.5, 900)).up).toBe(true);
});

// Spec: WA-14 T6 with T9 (Sol r1 P2-3, r2): above a waiting step the end is the log's own, just above the message box
// (here 100 px of a 400 px pane), within T3 Code's 40 px band; coming back there resumes following, and moving down past
// it into the step ends following, so the next reply doesn't pull the reader out of the step.
it("measures the end following keeps above a waiting step, and a move down past it into the step", () => {
  const box = (top: number, bottom: number) => ({ getBoundingClientRect: () => ({ top, bottom }) });
  const pane = { ...box(0, 400), scrollHeight: 2000, clientHeight: 400, scrollTop: 300 } as unknown as HTMLElement;
  const end = (bottom: number) => box(bottom - 1, bottom) as unknown as HTMLElement;
  expect(atFollowedEnd(pane, end(284), "paneEnd", 100)).toBe(false);
  expect(atFollowedEnd(pane, end(284), "newestEntry", 100)).toBe(true);
  expect(atFollowedEnd(pane, end(380), "newestEntry", 100)).toBe(false);
  expect(atFollowedEnd(pane, end(120), "newestEntry", 100)).toBe(false);
  expect(pastLogEnd(pane, end(120), "newestEntry", 100)).toBe(true);
  expect(pastLogEnd(pane, end(284), "newestEntry", 100)).toBe(false);
  expect(pastLogEnd(pane, end(120), "paneEnd", 100)).toBe(false);
  expect(after(["movedPastEnd"])).toEqual({ mode: "released", atEnd: true });
});

// Spec: the same (#204): only the reader's move up ends following; a key typed into the source editor moves its
// caret (#356).
it("reads a key as the reader's move up, but not one typed into the source editor", () => {
  const pane = document.createElement("div");
  pane.scrollTop = 50;
  const moves: boolean[] = [];
  pane.addEventListener("keydown", (event) => moves.push(startsMoveUp(event, pane)));
  pane.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowUp" }));
  pressInEditor("ArrowUp", pane);
  expect(moves).toEqual([true, false]);
});
