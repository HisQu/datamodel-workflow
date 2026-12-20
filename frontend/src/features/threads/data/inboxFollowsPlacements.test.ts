// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useInboxFollowsPlacements } from "./useThreadPlacements";

const { live, reread } = vi.hoisted(() => ({ live: { placementsChanged: 0 }, reread: vi.fn() }));
vi.mock("../live/threadLiveContext", () => ({ useLiveProject: () => ({ ...live }) }));
vi.mock("../../reviews", () => ({ rereadReviewInbox: reread }));

let host: HTMLDivElement;
let root: Root;
const Follower = () => {
  useInboxFollowsPlacements("project");
  return null;
};
const show = () => {
  act(() => {
    root.render(createElement(Follower));
  });
};
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  live.placementsChanged = 0;
  reread.mockClear();
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
});

// Spec: WEB-1 round 1 review, finding 3: what the person set aside follows their placements (module C's `set_aside`),
// so the top bar's count is read again when module C says their placements changed, wherever they are in the app, and
// when the other pane changed them; not on mount, where the inbox is read anyway.
it("reads the inbox again when the person's placements change, here or in the other pane", () => {
  show();
  expect(reread).not.toHaveBeenCalled();
  live.placementsChanged = 1;
  show();
  expect(reread).toHaveBeenCalledTimes(1);
  act(() => {
    window.dispatchEvent(new StorageEvent("storage", { key: "dmw.threadPlacementsChanged.project" }));
  });
  expect(reread).toHaveBeenCalledTimes(2);
});
