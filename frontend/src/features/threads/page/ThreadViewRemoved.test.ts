// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import ThreadView from "./ThreadView";

const answer = vi.hoisted((): { details: Record<string, unknown> } => ({ details: {} }));
vi.mock("../data/useThreadOverview", () => ({
  useThreadOverview: () => ({
    state: {
      status: "failed",
      error: {
        kind: "problem",
        problem: {
          type: "about:blank",
          title: "Not found",
          status: 404,
          detail: "No Thread has this ID.",
          code: "resource_not_found",
          details: { resource_kind: "thread", ...answer.details },
        },
      },
    },
    reload: () => undefined,
  }),
}));
vi.mock("../live/threadLiveContext", () => ({
  useWatchThread: () => undefined,
  useLiveRunFacts: () => null,
  useLiveEntries: () => undefined,
  useThreadLiveClient: () => ({}),
}));

async function shown(details: Record<string, unknown>): Promise<string> {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  answer.details = details;
  const container = document.createElement("div");
  const root = createRoot(container);
  const view = createElement(ThreadView, {
    threadId: "fictional-run",
    highlightedEntry: null,
    addressKey: "fictional",
    hostOfferId: null,
  });
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: ["/threads/fictional-run"] },
        createElement(
          Routes,
          null,
          createElement(Route, { path: "/threads/:threadId", element: view }),
          createElement(Route, { path: appPaths.threads(), element: createElement("p", null, "the Runs list") }),
        ),
      ),
    );
    await Promise.resolve();
  });
  const text = container.textContent;
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  return text;
}

// Spec: Johannes on live, 4 Nov 23:01: a removed Run still listed, "when i click it i get this [an error]". The
// orchestrator's brief: a removed Run's page goes to the Runs list instead of showing an error.
it("goes to the Runs list when the Run is gone, instead of showing an error", async () => {
  expect(await shown({})).toBe("the Runs list");
});

// Sol r1 S1: a Run whose start is still being written answers "not found" too ("No Thread has this ID yet",
// `starting` in its details); it exists, so its page stays and offers to try again.
it("stays on a Run whose start is still being written", async () => {
  expect(await shown({ starting: true })).not.toBe("the Runs list");
});
