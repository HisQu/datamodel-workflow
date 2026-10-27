// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { UiErrorException, type UiError } from "../../../errors/uiError";
import i18n from "../../../i18n";
import ProcessLibrary from "./ProcessLibrary";
import WorkflowLibrary from "./WorkflowLibrary";

const failure: UiError = {
  kind: "problem",
  problem: { type: "urn:dmw:error:internal", title: "Fictional failure", status: 500, detail: "", instance: "/fictional", code: "internal", requestId: "req-fictional-42", details: {} },
};
vi.mock("../../threads/prepare", () => ({ useThreadPreparation: () => ({ prepare: () => undefined }), useHerePath: () => "/workflows" }));
vi.mock("../../../api/content/workflowsApi", () => ({ listWorkflows: () => Promise.reject(new UiErrorException(failure)) }));
vi.mock("./libraryItems", () => ({ useLibraryItems: () => ({ state: { status: "failed", error: failure }, reload: () => undefined }) }));
vi.mock("../../../errors/uiError", async (importOriginal) => ({ ...(await importOriginal<object>()), reportUiError: () => undefined }));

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
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
});

async function render(element: ReturnType<typeof createElement>, path = "/") {
  const router = createMemoryRouter([{ path: "/", element }], { initialEntries: [path] });
  await act(async () => { root.render(createElement(RouterProvider, { router })); await Promise.resolve(); });
  await vi.waitFor(() => { expect(container.querySelector('[role="alert"]')).not.toBeNull(); });
}

const reference = () => i18n.t("errors.requestReference", { requestId: "req-fictional-42" });

// The full page keeps the request reference to report; the sidebar's short notice leaves it out.
describe.each([
  ["WorkflowLibrary", (compact: boolean) => createElement(WorkflowLibrary, { projectId: "fictional-project", compact }), "/"],
  ["ProcessLibrary", (compact: boolean) => createElement(ProcessLibrary, { projectId: "fictional-project", compact }), "/?tab=steps"],
] as const)("%s load failure", (_name, library, path) => {
  it("shows the request reference on the full page", async () => {
    await render(library(false), path);
    expect(container.textContent).toContain(reference());
  });

  it("shows the short notice in the sidebar", async () => {
    await render(library(true), path);
    expect(container.textContent).not.toContain(reference());
  });
});
