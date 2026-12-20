import { createElement, type ReactNode } from "react";
import { createMemoryRouter, createPath, type DataRouter } from "react-router";
import { afterEach } from "vitest";
import { WorkspaceController } from "./workspaceController";
import { WorkspaceContext } from "./workspaceContext";

const cleanups: (() => void)[] = [];
afterEach(() => {
  for (const cleanup of cleanups.splice(0).reverse()) cleanup();
});

/** A real workspace around an isolated page fixture. Its single-page setting keeps the
 * fixture's existing route assertions; placement choices have real multi-router tests.
 * Pass the page's data router when the fixture exercises navigation or a draft guard.
 */
export function withWorkspace(children: ReactNode, pageRouter?: DataRouter) {
  const router = createMemoryRouter([{ path: "*" }], {
    initialEntries: [pageRouter === undefined ? "/" : createPath(pageRouter.state.location)],
  });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "fictional-isolated-page", false);
  const tab = controller.getSnapshot().activeTab;
  const unmount = pageRouter === undefined ? () => undefined : controller.mountTab(tab, pageRouter);
  cleanups.push(() => {
    unmount();
    router.dispose();
  });
  return createElement(WorkspaceContext.Provider, { value: controller.workspaceOf(tab, true) }, children);
}
