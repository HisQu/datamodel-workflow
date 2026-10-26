// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import Tabs from "./Tabs";

type View = "first" | "second" | "third";

function Harness() {
  const [view, setView] = useState<View>("first");
  return createElement(
    Tabs<View>,
    {
      label: "Views",
      options: [
        { key: "first", label: "First" },
        { key: "second", label: "Second", disabled: true },
        { key: "third", label: "Third" },
      ],
      selected: view,
      onSelect: setView,
      children: view === "third" ? createElement("button", { type: "button" }, "Panel third") : `Panel ${view}`,
    },
  );
}

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => { await Promise.resolve(); root.render(createElement(Harness)); });
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

const tabs = () => [...container.querySelectorAll<HTMLButtonElement>('[role="tab"]')];
const press = async (key: string) => {
  const list = container.querySelector('[role="tablist"]');
  await act(async () => { await Promise.resolve(); list?.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true })); });
};

describe("Tabs", () => {
  it("names the panel by the selected tab and keeps only that tab in the tab order", () => {
    const panel = container.querySelector('[role="tabpanel"]');
    const [first] = tabs();
    expect(panel?.getAttribute("aria-labelledby")).toBe(first?.id);
    expect(first?.getAttribute("aria-controls")).toBe(panel?.id);
    expect(tabs().map((tab) => tab.tabIndex)).toEqual([0, -1, -1]);
  });

  it("moves with the arrow keys, Home and End, skips disabled tabs and focuses the one shown", async () => {
    await press("ArrowRight");
    expect(container.querySelector('[role="tabpanel"]')?.textContent).toBe("Panel third");
    expect(document.activeElement).toBe(tabs()[2]);
    await press("ArrowRight");
    expect(container.querySelector('[role="tabpanel"]')?.textContent).toBe("Panel first");
    await press("End");
    expect(container.querySelector('[role="tabpanel"]')?.textContent).toBe("Panel third");
    await press("Home");
    expect(container.querySelector('[role="tabpanel"]')?.textContent).toBe("Panel first");
  });

  it("puts a panel with nothing to focus in the tab order, and one with a control not", async () => {
    const panel = () => container.querySelector<HTMLElement>('[role="tabpanel"]');
    expect(panel()?.getAttribute("tabindex")).toBe("0");
    await press("End");
    expect(panel()?.hasAttribute("tabindex")).toBe(false);
    await press("Home");
    expect(panel()?.getAttribute("tabindex")).toBe("0");
  });
});
