// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../i18n";
import { useTabTitle } from "./useWorkspace";
import { WorkspaceContext } from "./workspaceContext";
import type { TabShows, Workspace } from "./workspaceTypes";

function Shows({ shows }: { shows: TabShows | null }) {
  useTabTitle(shows);
  return null;
}

it("names a tab after what it shows: a process schema as 'Process schema: …', a Thread, a document and the rest by their own name (IM-SHELL, F116)", async () => {
  await i18n.changeLanguage("en");
  const setTitle = vi.fn<(title: string | null) => void>();
  const workspace = { setTitle } as unknown as Workspace;
  const host = document.createElement("div");
  const root = createRoot(host);
  const show = async (shows: TabShows | null) => {
    await act(async () => {
      root.render(createElement(WorkspaceContext.Provider, { value: workspace }, createElement(Shows, { shows })));
      await Promise.resolve();
    });
  };
  await show({ kind: "workflow", name: "Annotate the letters" });
  await show({ kind: "thread", name: "Annotate letter 12" });
  await show({ kind: "document", name: "Letter 12" });
  // Spec: T-S1 says the workspace owner composes preparation titles from the page's content facts.
  await show({ kind: "preparation", heading: "Work on an item", name: "Annotate" });
  await show({ kind: "preparation", heading: "Start a Run", name: "" });
  await show(null);
  expect(setTitle.mock.calls).toEqual([
    ["Process schema: Annotate the letters"],
    ["Annotate letter 12"],
    ["Letter 12"],
    ["Work on an item: Annotate"],
    ["Start a Run"],
    [null],
  ]);
  act(() => {
    root.unmount();
  });
  // Spec: visual review of 25 Nov (SHELL-R2-2): a restored or reloaded tab keeps its name while its page loads; the name
  // a page gave goes back when the page no longer knows its thing.
  // keeps the tab's name while the page loads, and gives back only a name the page gave.
  {
    const setTitle = vi.fn<(title: string | null) => void>();
    const workspace = { setTitle } as unknown as Workspace;
    const root = createRoot(document.createElement("div"));
    const show = async (shows: TabShows | null) => {
      await act(async () => {
        root.render(createElement(WorkspaceContext.Provider, { value: workspace }, createElement(Shows, { shows })));
        await Promise.resolve();
      });
    };
    await show(null);
    expect(setTitle).not.toHaveBeenCalled();
    await show({ kind: "thread", name: "Annotate letter 12" });
    await show(null);
    expect(setTitle.mock.calls).toEqual([["Annotate letter 12"], [null]]);
    act(() => {
      root.unmount();
    });
  }
});
