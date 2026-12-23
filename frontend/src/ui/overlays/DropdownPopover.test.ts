// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import DropdownPopover from "./DropdownPopover";

// Spec: the 3 Dec session at 360 px: a locked button's panel, aligned to its button's right edge, ran off the window's
// left edge, so only its last line showed; and in the Runs sidebar the sidebar cut it off. Every popover stays inside
// what it shows in, the window or a sidebar that clips it, 8 px from its edges, wherever its anchor is.

afterEach(() => {
  vi.restoreAllMocks();
});

function openedAt(popover: DOMRect, sidebar: DOMRect | null = null): { translate: string; maxWidth: string } {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.spyOn(document.documentElement, "clientWidth", "get").mockReturnValue(360);
  const host = document.createElement("div");
  // The test DOM computes no layout style, so the sidebar's scrolling overflow is given here, as a browser computes it.
  const computed = window.getComputedStyle.bind(window);
  vi.spyOn(window, "getComputedStyle").mockImplementation((element) =>
    element === host && sidebar !== null ? ({ overflowX: "auto" } as CSSStyleDeclaration) : computed(element),
  );
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    return this === host && sidebar !== null ? sidebar : popover;
  });
  const root = createRoot(host);
  act(() => {
    root.render(createElement(DropdownPopover, { open: true, width: "lg", children: "A fictional panel" }));
  });
  const style = host.querySelector<HTMLElement>(".app-dropdown-popover")?.style;
  const shown = { translate: style?.translate ?? "missing", maxWidth: style?.maxWidth ?? "missing" };
  act(() => {
    root.unmount();
  });
  return shown;
}

it.each([
  [
    "runs off the window's left edge",
    new DOMRect(-100, 40, 344, 200),
    null,
    { translate: "108px 0", maxWidth: "344px" },
  ],
  [
    "runs off the window's right edge",
    new DOMRect(100, 40, 344, 200),
    null,
    { translate: "-92px 0", maxWidth: "344px" },
  ],
  ["fits where it opened", new DOMRect(8, 40, 300, 200), null, { translate: "", maxWidth: "344px" }],
  [
    "is clipped by a sidebar narrower than the window",
    new DOMRect(8, 40, 384, 200),
    new DOMRect(0, 0, 240, 1000),
    { translate: "", maxWidth: "224px" },
  ],
])("moves a popover that %s into the window, or the sidebar that clips it", (_case, opened, clip, expected) => {
  expect(openedAt(opened, clip)).toEqual(expected);
});

it("places an open popover again when the window narrows", () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const width = vi.spyOn(document.documentElement, "clientWidth", "get").mockReturnValue(360);
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(new DOMRect(8, 40, 300, 200));
  const host = document.createElement("div");
  const root = createRoot(host);
  act(() => {
    root.render(createElement(DropdownPopover, { open: true, width: "lg", children: "A fictional panel" }));
  });
  width.mockReturnValue(320);
  window.dispatchEvent(new Event("resize"));
  expect(host.querySelector<HTMLElement>(".app-dropdown-popover")?.style.maxWidth).toBe("304px");
  act(() => {
    root.unmount();
  });
});
