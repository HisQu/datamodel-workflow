// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import type { ThreadLiveClient } from "../live/threadLiveClient";
import { ThreadLiveContext } from "../live/threadLiveContext";
import RemoveRunDialog from "./RemoveRunDialog";

vi.mock("../../../api/threads/runRemovalApi", () => ({
  previewRunRemoval: () => Promise.resolve({ digest: "fictional-digest", removable: true }),
  removeRun: vi.fn(() => Promise.resolve()),
}));
vi.mock("./removalLines", () => ({ removalLines: () => ({ goes: [], keeps: [] }) }));

// Spec: Johannes on live, 4 Nov 23:01: "after removing a durchlauf i foudn an error, it still shows it in the left
// sidebar and when i click it i get this … If i then press ctrl + shift + r it is removed." The orchestrator's brief:
// after a removal, the removed Run leaves the sidebar at once. The sidebar shows the list the live socket follows; the
// tab that removed the Run tells that list itself, not only the server's feed, then shows the Runs list.
it("takes a Run it removed out of the followed Runs list at once, then shows the Runs list", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const threadRemoved = vi.fn();
  const live = { threadRemoved } as unknown as ThreadLiveClient;
  const container = document.createElement("div");
  document.body.append(container);
  const root = createRoot(container);
  const dialog = createElement(RemoveRunDialog, {
    projectId: "fictional-project",
    threadId: "fictional-run",
    title: "A fictional Run",
    onClose: () => undefined,
  });
  await act(async () => {
    root.render(
      createElement(
        ThreadLiveContext.Provider,
        { value: live },
        createElement(
          MemoryRouter,
          { initialEntries: ["/threads/fictional-run"] },
          createElement(
            Routes,
            null,
            createElement(Route, { path: "/threads/:threadId", element: dialog }),
            createElement(Route, { path: appPaths.threads(), element: createElement("p", null, "the Runs list") }),
          ),
        ),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  const remove = [...document.body.querySelectorAll("button")].find(
    (button) => button.textContent === i18n.t("threads.actions.remove"),
  );
  expect(remove).toBeDefined();
  await act(async () => {
    remove?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(threadRemoved).toHaveBeenCalledWith("fictional-project", "fictional-run");
  expect(document.body.textContent).toContain("the Runs list");
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});
