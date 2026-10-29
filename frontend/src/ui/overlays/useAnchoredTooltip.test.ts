// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useAnchoredTooltip } from "./useAnchoredTooltip";

let host: HTMLDivElement;
let root: Root;

function Probe({ buttonShown = true }: { buttonShown?: boolean }) {
  const tooltip = useAnchoredTooltip<string>();
  return createElement("div", null,
    buttonShown ? createElement("button", { id: "focused", ...tooltip.focusProps("focused note") }) : null,
    createElement("span", { id: "hovered", ...tooltip.hoverProps("hovered note") }),
    createElement("output", null, tooltip.shown?.content ?? "none"));
}
const shown = () => host.querySelector("output")?.textContent;
const element = (id: string) => {
  const found = host.querySelector<HTMLElement>(`#${id}`);
  if (found === null) throw new Error(`Missing #${id}`);
  return found;
};
const step = async (action: () => void) => { await act(async () => { action(); await Promise.resolve(); }); };

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await step(() => { root.render(createElement(Probe)); });
});
afterEach(async () => {
  await step(() => { root.unmount(); });
  host.remove();
  vi.unstubAllGlobals();
});

it("shows hover over focus, and keeps the focused note when the pointer leaves", async () => {
  await step(() => { element("focused").focus(); });
  expect(shown()).toBe("focused note");
  await step(() => { element("hovered").dispatchEvent(new MouseEvent("mouseover", { bubbles: true })); });
  expect(shown()).toBe("hovered note");
  await step(() => { element("hovered").dispatchEvent(new MouseEvent("mouseout", { bubbles: true })); });
  expect(shown()).toBe("focused note");
});

it("stays with its element when a pane scrolls, as focusing scrolls it into view", async () => {
  await step(() => { element("focused").focus(); });
  await step(() => { host.dispatchEvent(new Event("scroll")); });
  expect(shown()).toBe("focused note");
});

it("closes on Escape", async () => {
  await step(() => { element("focused").focus(); });
  await step(() => { window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" })); });
  expect(shown()).toBe("none");
});

it("goes with its element when a render removes it", async () => {
  await step(() => { element("focused").focus(); });
  await step(() => { root.render(createElement(Probe, { buttonShown: false })); });
  expect(shown()).toBe("none");
});
