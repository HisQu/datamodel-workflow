// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, createPath, MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceController } from "../../../shell/workspace/workspaceController";
import { WorkspaceContext } from "../../../shell/workspace/workspaceContext";
import CorpusSearch from "./CorpusSearch";

vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
vi.mock("../../../api/content/corporaApi", () => ({
  listCorpora: () =>
    Promise.resolve([
      {
        corpusId: "letters",
        name: "Fictional letters",
        latestVersion: { collectionId: "letters", commit: "c".repeat(40) },
        segmentation: {},
        segmentTypes: [],
        unitTypes: [],
        writesShortKeys: false,
        segmentLabels: {},
      },
    ]),
}));
vi.mock("../../../api/content/searchApi", async (original) => ({
  ...(await original()),
  readSearchEngine: () => Promise.resolve({ engine: "mongodb_search", features: ["fuzzy"] }),
  searchCorpora: () =>
    Promise.resolve({
      corpusVersions: [],
      engine: { engine: "mongodb_search", features: ["fuzzy"] },
      cleared: false,
      total: 0,
      nextOffset: null,
      index: "ready",
      hits: [
        {
          corpusVersion: { collectionId: "letters", commit: "c".repeat(40) },
          document: { documentId: "letter", version: "b".repeat(40) },
          segmentPath: "head",
          documentKey: "Letter 1",
          shortKey: null,
          snippet: { text: "charter", matches: [[0, 7] as const] },
          unitPath: null,
          context: null,
          contextPath: null,
          attached: [],
          byKey: false,
        },
      ],
    }),
}));

afterEach(() => {
  localStorage.clear();
  vi.useRealTimers();
});

// Spec: Johannes, 5 Nov 17:51: search click and Enter open the whole document according to
// Content opens, through the real workspace owner; explicit Open beside is still available.
// The hit opened again focuses the tab it is open in, adding none (#224 walk, 19 Nov).
it.each([false, true])(
  "opens a search hit by click and Enter with the account choice (new tab: %s)",
  async (inNewTab) => {
    vi.useFakeTimers();
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    await i18n.changeLanguage("en");
    const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const controller = new WorkspaceController(
      { router, isWorkspacePath: () => true },
      "fictional-search-layout",
      inNewTab,
    );
    const detach = controller.attach();
    const caller = controller.getSnapshot().activeTab;
    const pageRouter = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
    const unmountTab = controller.mountTab(caller, pageRouter);
    const host = document.createElement("div");
    const root = createRoot(host);
    try {
      await act(async () => {
        await Promise.resolve();
        root.render(
          createElement(
            WorkspaceContext.Provider,
            { value: controller.workspaceOf(caller, true) },
            createElement(
              MemoryRouter,
              null,
              createElement(CorpusSearch, {
                projectId: "fictional",
                hitAction: {
                  kind: "open",
                  routeOf: (address) => appPaths.sourceDocument(address.document, address.segmentPath),
                  placement: "content",
                },
              }),
            ),
          ),
        );
      });
      const input = host.querySelector<HTMLInputElement>("input[type=search]");
      if (input === null) throw new Error("no search input");
      await act(async () => {
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, "charter");
        input.dispatchEvent(new Event("input", { bubbles: true }));
        await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
      });
      const route = `/documents/letter@${"b".repeat(40)}`;
      for (const action of ["click", "enter"]) {
        await act(async () => {
          if (action === "click") host.querySelector<HTMLAnchorElement>("li a")?.click();
          else input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
          await Promise.resolve();
        });
        expect(createPath(router.state.location)).toBe(route);
        expect(controller.getSnapshot().openRoutes).toHaveLength(inNewTab ? 2 : 1);
        expect(createPath(pageRouter.state.location)).toBe(inNewTab ? "/documents" : route);
      }
      expect(host.querySelector('li button[aria-label="Open beside"]')).not.toBeNull();
      expect(host.querySelector('li button[aria-label="Open in new tab"]') === null).toBe(inNewTab);
    } finally {
      await act(async () => {
        await Promise.resolve();
        root.unmount();
      });
      unmountTab();
      detach();
      router.dispose();
      pageRouter.dispose();
    }
  },
);
