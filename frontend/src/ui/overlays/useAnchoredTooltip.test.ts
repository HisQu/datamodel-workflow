// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import AnchoredTooltip from "./AnchoredTooltip";
import { useAnchoredTooltip } from "./useAnchoredTooltip";

let host: HTMLDivElement;
let root: Root;

function Probe({ buttonShown = true, hoverShown = true }: { buttonShown?: boolean; hoverShown?: boolean }) {
  const tooltip = useAnchoredTooltip<string>();
  return createElement("div", null,
    buttonShown ? createElement("button", { id: "focused", ...tooltip.focusProps("focused note") }) : null,
    hoverShown ? createElement("span", { id: "hovered", ...tooltip.hoverProps("hovered note") }) : null,
    createElement("output", null, tooltip.shown?.content ?? "none"),
    tooltip.shown === null ? null : createElement(AnchoredTooltip, { anchor: tooltip.shown.anchor, children: createElement("span", { id: "tooltip-text" }, tooltip.shown.content) }));
}
const shown = () => host.querySelector("output")?.textContent;
const element = (id: string) => {
  const found = host.querySelector<HTMLElement>(`#${id}`);
  if (found === null) throw new Error(`Missing #${id}`);
  return found;
};
const step = async (action: () => void) => { await act(async () => { action(); await Promise.resolve(); }); };
const tooltipElement = () => {
  const found = document.querySelector<HTMLElement>(".app-anchored-tooltip");
  if (found === null) throw new Error("Missing tooltip");
  return found;
};
const move = async (from: Element, to: Element) => {
  await step(() => {
    from.dispatchEvent(new MouseEvent("mouseout", { bubbles: true, relatedTarget: to }));
    to.dispatchEvent(new MouseEvent("mouseover", { bubbles: true, relatedTarget: from }));
  });
};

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

// Spec: WCAG 2.1 1.4.13 and the hoverable-tooltip brief: entering the tooltip keeps it
// visible; leaving both the tooltip and anchor dismisses it.
it("keeps the note while the pointer moves onto its tooltip, within it and back to the anchor", async () => {
  const anchor = element("hovered");
  await move(document.body, anchor);
  const tooltip = tooltipElement();
  await move(anchor, tooltip);
  expect(shown()).toBe("hovered note");
  expect(tooltip.isConnected).toBe(true);
  const text = tooltip.querySelector("span");
  if (text === null) throw new Error("Missing tooltip text");
  await move(tooltip, text);
  expect(shown()).toBe("hovered note");
  await move(text, anchor);
  expect(shown()).toBe("hovered note");
  await move(anchor, tooltipElement());
  await move(tooltipElement(), document.body);
  expect(shown()).toBe("none");
  expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
});

// Spec: WCAG 2.1 1.4.13: Escape dismisses the tooltip without moving pointer or focus.
it("dismisses a hovered tooltip with Escape, consumes the key and stays closed", async () => {
  await move(document.body, element("hovered"));
  const tooltip = tooltipElement();
  await move(element("hovered"), tooltip);
  expect(tooltip.isConnected).toBe(true);
  const escape = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
  await step(() => { window.dispatchEvent(escape); });
  expect(escape.defaultPrevented).toBe(true);
  expect(shown()).toBe("none");
  await move(tooltip, document.body);
  expect(shown()).toBe("none");
});

// Spec: the brief preserves removed-anchor cleanup, including while hovering its portal.
it("removes a hovered tooltip when its anchor is removed", async () => {
  await move(document.body, element("hovered"));
  await move(element("hovered"), tooltipElement());
  expect(shown()).toBe("hovered note");
  await step(() => { root.render(createElement(Probe, { hoverShown: false })); });
  expect(shown()).toBe("none");
  expect(document.querySelector(".app-anchored-tooltip")).toBeNull();
});

// Spec: S1's gap must pass clicks through, while WCAG 1.4.13 still permits traversal.
it("keeps hover through a hit-test-free gap and closes when the pointer leaves that gap", async () => {
  const anchor = element("hovered");
  await move(document.body, anchor);
  const tooltip = tooltipElement();
  const surface = tooltip.firstElementChild;
  if (surface === null) throw new Error("Missing tooltip surface");
  vi.spyOn(tooltip, "getBoundingClientRect").mockReturnValue(new DOMRect(10, 20, 100, 34));
  vi.spyOn(surface, "getBoundingClientRect").mockReturnValue(new DOMRect(10, 24, 100, 30));
  await step(() => {
    anchor.dispatchEvent(new MouseEvent("mouseout", { bubbles: true, relatedTarget: document.body, clientX: 50, clientY: 22 }));
    document.body.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, clientX: 50, clientY: 22 }));
  });
  expect(shown()).toBe("hovered note");
  await step(() => { document.body.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, clientX: 200, clientY: 22 })); });
  expect(shown()).toBe("none");
});
