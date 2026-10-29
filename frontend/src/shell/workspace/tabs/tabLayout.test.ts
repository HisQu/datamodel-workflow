// @vitest-environment happy-dom
import { Layout, type TabNode } from "flexlayout-react";
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { freshLayout, showBeside, tabsOf, type TabLayoutModel } from "./tabLayout";

let host: HTMLDivElement;
let root: Root;

async function render(model: TabLayoutModel) {
  await act(async () => {
    root.render(createElement(Layout, { model, factory: (node: TabNode) => createElement("p", null, node.getName()) }));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  host.remove();
  vi.unstubAllGlobals();
});

describe("the tab layout (F90)", () => {
  it("keeps every group in view when a tab is double-clicked, so a drag to an edge can still split", async () => {
    const model = freshLayout("/workflows");
    const [workflows] = tabsOf(model);
    if (workflows === undefined) throw new Error("no first tab");
    const beside = showBeside(model, workflows, "/threads", false);
    if (beside === null) throw new Error("no group beside");
    model.doAction(beside);
    await render(model);
    const tab = [...host.querySelectorAll(".flexlayout__tab_button")].find((button) => button.textContent.includes("/workflows"));
    if (tab === undefined) throw new Error("no /workflows tab shown");

    // A maximized group hid the others, and FlexLayout takes no split while one is (29 Oct).
    await act(async () => { tab.dispatchEvent(new MouseEvent("dblclick", { bubbles: true })); await Promise.resolve(); });
    expect(model.getMaximizedTabset()?.getId()).toBeUndefined();
  });
});
