// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import ThreadView from "./ThreadView";

const notFound = vi.hoisted(() => ({ kind: "problem", problem: { type: "about:blank", title: "Not found", status: 404, detail: "No Thread has this ID.", code: "resource_not_found", details: { resource_kind: "thread" } } }));
vi.mock("../data/useThreadOverview", () => ({ useThreadOverview: () => ({ state: { status: "failed", error: notFound }, reload: () => undefined }) }));
vi.mock("../live/threadLiveContext", () => ({ useLiveThread: () => undefined, useThreadLiveClient: () => ({}) }));

// Spec: Johannes on live, 4 Nov 23:01: a removed Run still listed, "when i click it i get this [an error]". The
// orchestrator's brief: a removed Run's page goes to the Runs list instead of showing an error.
it("goes to the Runs list when the Run is gone, instead of showing an error", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const container = document.createElement("div");
  const root = createRoot(container);
  const view = createElement(ThreadView, { threadId: "fictional-run", highlightedEntry: null, addressKey: "fictional", hostOfferId: null });
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: ["/threads/fictional-run"] }, createElement(Routes, null,
      createElement(Route, { path: "/threads/:threadId", element: view }),
      createElement(Route, { path: appPaths.threads(), element: createElement("p", null, "the Runs list") }),
    )));
    await Promise.resolve();
  });
  expect(container.textContent).toBe("the Runs list");
  await act(async () => { root.unmount(); await Promise.resolve(); });
});
