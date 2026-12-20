// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import "../i18n";
import Sidebar from "./Sidebar";

vi.mock("../features/sources", () => ({ SourcesSidebar: () => null }));
vi.mock("../features/threads", () => ({ ThreadsSidebar: () => null }));
vi.mock("../features/workflows", () => ({ WorkflowsSidebar: () => null }));

let host: HTMLDivElement;
let root: Root;

async function render(section: "sources" | "threads" = "sources") {
  await act(async () => {
    root.render(createElement(Sidebar, { open: true, section, onOpenChange: () => undefined }));
    await Promise.resolve();
  });
}
const handle = () => {
  const separator = host.querySelector<HTMLElement>("[role=separator]");
  if (separator === null) throw new Error("Missing the sidebar's resize handle");
  return separator;
};
const width = () => Number(handle().getAttribute("aria-valuenow"));
const shownWidth = () => host.querySelector("aside")?.style.width;
async function press(key: string) {
  await act(async () => {
    handle().dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
    await Promise.resolve();
  });
}

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  window.localStorage.clear();
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
});

// Spec: F138 (Johannes, 2 Nov: "resize the sidebar horizontally to see more o the description"): the
// sidebar has a handle at its edge, as an editor's side bar does; the arrow keys and a drag change its
// width within bounds, and the width stays as the user left it. Every section's sidebar has it, through
// the one frame they share (P-A).
it("resizes the sidebar by keyboard and by dragging its edge, within bounds, and keeps the width", async () => {
  await render();
  const start = width();
  expect(shownWidth()).toBe(`${String(start)}px`);
  await press("ArrowRight");
  expect(width()).toBeGreaterThan(start);
  expect(shownWidth()).toBe(`${String(width())}px`);
  await press("End");
  const widest = width();
  await press("ArrowRight");
  expect(width()).toBe(widest);
  await press("Home");
  expect(width()).toBeLessThanOrEqual(start);

  // The aside starts at x = 0 here, so the pointer's x is the width it asks for.
  const target = Math.round((start + widest) / 2);
  await act(async () => {
    handle().dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, pointerId: 1, clientX: width() }));
    await Promise.resolve();
  });
  await act(async () => {
    window.dispatchEvent(new PointerEvent("pointermove", { bubbles: true, pointerId: 1, clientX: target }));
    await Promise.resolve();
  });
  await act(async () => {
    window.dispatchEvent(new PointerEvent("pointerup", { bubbles: true, pointerId: 1, clientX: target }));
    await Promise.resolve();
  });
  expect(width()).toBe(target);
  // The walk of 2 Nov: pressed by the pointer, the edge takes the focus, so the arrow keys go on from there.
  expect(document.activeElement).toBe(handle());
  // Released, the pointer no longer resizes it.
  await act(async () => {
    window.dispatchEvent(new PointerEvent("pointermove", { bubbles: true, pointerId: 1, clientX: widest }));
    await Promise.resolve();
  });
  expect(width()).toBe(target);

  act(() => {
    root.unmount();
  });
  root = createRoot(host);
  await render("threads");
  expect(width()).toBe(target);
});

// Spec: F138 with Sol S1 (2 Nov): the sidebar never takes more than half its pane, and the handle holds the
// width it shows, so End in an 800 px pane stops at 400 px and the next arrow key moves it at once.
it("stops at half its pane, and the arrow keys move it from the width it shows", async () => {
  host.getBoundingClientRect = () => DOMRect.fromRect({ x: 0, y: 0, width: 800, height: 600 });
  await render();
  await press("End");
  expect(width()).toBe(400);
  expect(shownWidth()).toBe("400px");
  await press("ArrowLeft");
  expect(width()).toBeLessThan(400);
});
