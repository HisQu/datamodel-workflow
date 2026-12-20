// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useDataModel } from "./dataModelContext";
import TermsPage from "./TermsPage";

/**
 * Spec: REV-07 (review of 10 Nov); IM-DATA-MODEL, F77 "a real empty state when a project has no data model";
 * IM-THREAD O5, a person who meets a dead end has a way on. A new project has no model version at all: its Data
 * model page offers the project's New Run, as a version without a module of its own does (the orchestrator,
 * 10 Nov, PRV-095). Fictional data only.
 */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { language: "en" } }) }));
vi.mock("./dataModelContext", () => ({ useDataModel: vi.fn() }));
vi.mock("../../threads", () => ({
  NewThreadButton: ({ projectId }: { projectId: string }) =>
    createElement("button", { type: "button", "data-project": projectId }, "new run"),
}));

const PROJECT = "fictional-letters";
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

it("offers a new Run where a new project has no model version yet", async () => {
  vi.mocked(useDataModel).mockReturnValue({
    projectId: PROJECT,
    versions: { status: "loaded", value: [] },
    reloadVersions: () => undefined,
    chosenVersion: null,
    versionName: () => "",
    failingTerms: null,
  });
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(TermsPage)));
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });

  expect(container.textContent).toContain("ontologyViewer.empty.title");
  expect(container.querySelector(`button[data-project="${PROJECT}"]`)).not.toBeNull();
});
