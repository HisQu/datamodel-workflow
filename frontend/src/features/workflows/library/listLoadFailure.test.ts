// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UiErrorException, type UiError } from "../../../errors/uiError";
import i18n from "../../../i18n";
import StepPicker from "../edit/StepPicker";
import WorkflowLibrary from "./WorkflowLibrary";

const failure: UiError = {
  kind: "problem",
  problem: {
    type: "urn:dmw:error:internal",
    title: "Fictional failure",
    status: 500,
    detail: "",
    instance: "/fictional",
    code: "internal",
    requestId: "req-fictional-42",
    details: {},
  },
};
vi.mock("../../threads/prepare", () => ({
  useThreadPreparation: () => ({ prepare: () => undefined }),
  useHerePath: () => "/workflows",
}));
vi.mock("../../../api/content/workflowsApi", () => ({
  listWorkflows: () => Promise.reject(new UiErrorException(failure)),
}));
// Until the server lists steps, the picker's read fails; it says so and offers nothing else.
vi.mock("../edit/pickerItems", () => ({
  usePickerItems: () => ({ state: { status: "failed", error: failure }, reload: () => undefined }),
}));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ projects: { status: "loading" } }),
  useProjectName: () => undefined,
}));
vi.mock("../../../errors/uiError", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  reportUiError: () => undefined,
}));

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

async function render(element: ReturnType<typeof createElement>, path = "/") {
  const router = createMemoryRouter([{ path: "/", element }], { initialEntries: [path] });
  await act(async () => {
    root.render(createElement(RouterProvider, { router }));
    await Promise.resolve();
  });
  await vi.waitFor(() => {
    expect(container.querySelector('[role="alert"]')).not.toBeNull();
  });
}

const reference = () => i18n.t("errors.requestReference", { requestId: "req-fictional-42" });

// Side lists show the short notice, without the request reference.
describe.each([
  ["the sidebar's Workflows", () => createElement(WorkflowLibrary, { projectId: "fictional-project" })],
  [
    "the editor's step picker",
    () =>
      createElement(StepPicker, {
        projectId: "fictional-project",
        selfItemId: "fictional-workflow",
        onAdd: () => undefined,
        onNewStep: () => undefined,
      }),
  ],
] as const)("%s load failure", (_name, list) => {
  it("shows the short notice and nothing to add", async () => {
    await render(list());
    expect(container.textContent).not.toContain(reference());
    expect(container.querySelector("[draggable='true']")).toBeNull();
  });
});
