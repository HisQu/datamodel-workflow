// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import ModelVersionPicker from "./ModelVersionPicker";

const commit = "123abc".repeat(6) + "123a";
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "fictional-project" }),
}));
vi.mock("../../../api/content/workflowsApi", () => ({
  listContentVersions: () =>
    Promise.resolve([
      {
        reference: `collection@${commit}`,
        commit,
        committedAt: "2026-10-19T12:00:00Z",
        message: "Internal subject",
        author: null,
      },
    ]),
}));
vi.mock("../../../api/content/versionsApi", () => ({ getVersionLabels: () => Promise.resolve([]) }));

// Spec: F77: even a pinned model outside the listing page is named by its release or date.
it("names an older unlisted model by date instead of a sliced hash", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(
        createElement(
          MemoryRouter,
          null,
          createElement(ModelVersionPicker, {
            page: "terms",
            versions: [],
            labels: { status: "loaded", value: new Map() },
            chosenVersion: commit,
          }),
        ),
      );
      await Promise.resolve();
    });
    expect(host.textContent).toContain("Oct 19, 2026");
    expect(host.textContent).not.toContain("123abc");
  } finally {
    act(() => {
      root.unmount();
    });
    vi.unstubAllGlobals();
  }
});
