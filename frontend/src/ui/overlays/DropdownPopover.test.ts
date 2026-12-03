// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { afterEach, expect, it, vi } from "vitest";
import DropdownPopover from "./DropdownPopover";

// Spec: the 3 Dec session at 360 px: a locked button's panel, aligned to its button's right edge, ran off the window's
// left edge, so only its last line showed. Every popover stays inside the window, 8 px from its edges, wherever its anchor is.

afterEach(() => { vi.restoreAllMocks(); });

function openedAt(left: number, width: number): string {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.spyOn(document.documentElement, "clientWidth", "get").mockReturnValue(360);
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(new DOMRect(left, 40, width, 200));
  const host = document.createElement("div");
  const root = createRoot(host);
  act(() => { root.render(createElement(DropdownPopover, { open: true, width: "lg", children: "A fictional panel" })); });
  const translate = host.querySelector<HTMLElement>(".app-dropdown-popover")?.style.translate ?? "missing";
  act(() => { root.unmount(); });
  return translate;
}

it.each([
  ["runs off the left edge", -100, 344, "108px 0"],
  ["runs off the right edge", 100, 344, "-92px 0"],
  ["fits where it opened", 8, 300, ""],
])("moves a popover that %s into the window", (_case, left, width, translate) => {
  expect(openedAt(left, width)).toBe(translate);
});
