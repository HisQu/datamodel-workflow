// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { modifiedLinkClick } from "./tabs/modifiedLinkClick";
import WorkspaceLink from "./WorkspaceLink";

const open = vi.hoisted(() => vi.fn());
// A tab outside every project: its links' addresses are their routes (`addressOf`, tested in projectTabs.test.ts).
vi.mock("./useWorkspace", () => ({ useWorkspace: () => ({ open, addressOf: (route: string) => route }) }));

it("opens a plain click where its page goes, and a Ctrl or middle click in a new tab, as a link (F90 Q2, TR-B4-02)", async () => {
  const placed = vi.fn();
  const handler = modifiedLinkClick(placed);
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  await act(async () => {
    root.render(
      createElement(
        "div",
        { onClickCapture: handler, onAuxClickCapture: handler },
        createElement(WorkspaceLink, { route: "/items/result@v1", placement: "beside", children: "Open result" }),
      ),
    );
    await Promise.resolve();
  });
  const link = host.querySelector("a");
  expect(link?.getAttribute("href")).toBe("/items/result@v1");
  await act(async () => {
    link?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0 }));
    link?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0, ctrlKey: true }));
    link?.dispatchEvent(new MouseEvent("auxclick", { bubbles: true, cancelable: true, button: 1 }));
    await Promise.resolve();
  });
  expect(open.mock.calls).toEqual([["/items/result@v1", { placement: "beside" }]]);
  expect(placed.mock.calls).toEqual([
    ["/items/result@v1", "newTab"],
    ["/items/result@v1", "newTab"],
  ]);
  act(() => {
    root.unmount();
  });
  host.remove();
});
