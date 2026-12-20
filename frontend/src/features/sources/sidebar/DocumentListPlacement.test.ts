// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, createPath, RouterProvider } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { WorkspaceController } from "../../../shell/workspace/workspaceController";
import { WorkspaceContext } from "../../../shell/workspace/workspaceContext";
import DocumentList from "./DocumentList";

vi.mock("../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
afterEach(() => {
  localStorage.clear();
});

// Spec: Johannes, 5 Nov 17:51; sol-loop S1: an ordinary document link follows Content opens,
// preserving the calling page in new-tab mode and replacing it in same-page mode.
it.each([false, true])("opens a document-list link with the account choice (new tab: %s)", async (inNewTab) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
  const controller = new WorkspaceController(
    { router, isWorkspacePath: () => true },
    "fictional-document-list",
    inNewTab,
  );
  const detach = controller.attach();
  const caller = controller.getSnapshot().activeTab;
  const route = "/documents/fictional-letter@v1";
  const pageRouter = createMemoryRouter(
    [
      {
        path: "*",
        element: createElement(DocumentList, {
          filtered: false,
          documents: [
            { ref: { documentId: "fictional-letter", version: "v1" }, key: "Letter 1", shortKey: null, attached: [] },
          ],
          selectedDocumentId: null,
          hasMore: false,
          loadingMore: false,
          onLoadMore: () => undefined,
        }),
      },
    ],
    { initialEntries: ["/documents"] },
  );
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
          createElement(RouterProvider, { router: pageRouter }),
        ),
      );
    });
    const link = host.querySelector<HTMLAnchorElement>("li a");
    expect(link?.getAttribute("href")).toBe(route);
    await act(async () => {
      link?.click();
      await Promise.resolve();
    });
    expect(createPath(pageRouter.state.location)).toBe(inNewTab ? "/documents" : route);
    expect(controller.getSnapshot().openRoutes).toEqual(inNewTab ? ["/documents", route] : [route]);
    expect(createPath(router.state.location)).toBe(route);
  } finally {
    await act(async () => {
      await Promise.resolve();
      root.unmount();
    });
    unmountTab();
    detach();
    pageRouter.dispose();
    router.dispose();
  }
});
