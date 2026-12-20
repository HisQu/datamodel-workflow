// @vitest-environment happy-dom
import { withWorkspace } from "../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { appPaths } from "../../shared/routing/appPaths";
import { readCurrentItem } from "./currentItem";
import ReplacementLine from "./ReplacementLine";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("./currentItem", () => ({ readCurrentItem: vi.fn() }));

const ITEM_ID = "01fictional-replacement";

async function render(): Promise<{ container: HTMLElement; unmount: () => Promise<void> }> {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const container = document.createElement("div");
  const root = createRoot(container);
  const router = createMemoryRouter([
    { path: "/", element: createElement(ReplacementLine, { projectId: "fictional-project", itemId: ITEM_ID }) },
  ]);
  await act(async () => {
    root.render(withWorkspace(createElement(RouterProvider, { router }), router));
    await Promise.resolve();
  });
  return {
    container,
    unmount: () =>
      act(async () => {
        root.unmount();
        await Promise.resolve();
      }),
  };
}

/** The text a reader sees: without tooltips and screen-reader descriptions, where the exact
 * reference waits. */
function visibleText(container: HTMLElement): string {
  const copy = container.cloneNode(true) as HTMLElement;
  copy.querySelectorAll('[role="tooltip"], .sr-only').forEach((hidden) => {
    hidden.remove();
  });
  return copy.textContent;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

it("names the replacing item and links its latest version, without showing its ID", async () => {
  vi.mocked(readCurrentItem).mockResolvedValue({
    reference: `${ITEM_ID}@abc123`,
    itemId: ITEM_ID,
    kind: "prompt",
    name: "Extract petitions, second edition",
    text: "",
    textIsTurtle: false,
    definition: null,
    markdown: null,
  });
  const { container, unmount } = await render();
  try {
    const link = container.querySelector("a");
    expect(link?.textContent).toBe("Extract petitions, second edition");
    expect(link?.getAttribute("href")).toBe(appPaths.item(`${ITEM_ID}@abc123`));
    expect(visibleText(container)).not.toContain(ITEM_ID);
  } finally {
    await unmount();
  }
});

it("keeps the ID copyable but hidden when the item is not in the latest version", async () => {
  vi.mocked(readCurrentItem).mockResolvedValue(null);
  const { container, unmount } = await render();
  try {
    expect(container.querySelector("a")).toBeNull();
    expect(container.querySelector("button")).not.toBeNull();
    expect(visibleText(container)).not.toContain(ITEM_ID);
  } finally {
    await unmount();
  }
});
