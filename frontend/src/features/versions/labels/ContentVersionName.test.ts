// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { createMemoryRouter, RouterProvider, Route, Routes, useParams } from "react-router";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import ContentVersionName from "./ContentVersionName";
import { useProjects } from "../../../projects/projectContext";

const menu = vi.hoisted(() => ({ project: "other-project" }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: menu.project, selectProject: (project: string) => { menu.project = project; } }) }));
function Destination() {
  return createElement("p", null, `${useProjects().selectedProjectId ?? ""} ${useParams()["ontologyVersion"] ?? ""}`);
}

const RELEASED = `collection@${"a".repeat(40)}`;
const DRAFT = `collection@${"b".repeat(40)}`;
vi.mock("../../../api/content/workflowsApi", () => ({ listContentVersions: (_project: string, _signal: AbortSignal, commit?: string) => Promise.resolve((commit === undefined ? [] : [RELEASED, DRAFT].filter((reference) => reference.endsWith(`@${commit}`))).map((reference) => ({ reference, commit: reference.split("@")[1], committedAt: "2026-10-19T12:00:00Z", message: "Internal commit subject" }))) }));
vi.mock("../../../api/content/versionsApi", () => ({ getVersionLabels: () => Promise.resolve([
  { reference: RELEASED, label: { itemId: null, reference: RELEASED, version: "1.3.0", changeLine: "Fictional change", bump: "minor", reasons: [], confirmed: true, labelledAt: "2026-10-20T12:00:00Z" } },
  { reference: DRAFT, label: null },
]) }));

// Spec: F77 / PK-8: model versions use their release number, or their date before release, never a commit subject or ID.
it.each([[RELEASED, "1.3.0"], [DRAFT, "Oct 19, 2026"], ["a".repeat(40), "1.3.0"], ["b".repeat(40), "Oct 19, 2026"]])("names %s by %s", async (reference, expected) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  menu.project = "other-project";
  const host = document.createElement("div");
  const root = createRoot(host);
  const router = createMemoryRouter([{ path: "*", element: createElement(Routes, null,
    createElement(Route, { path: "/", element: createElement(ContentVersionName, { projectId: "bound-project", reference }) }),
    createElement(Route, { path: "/data-model/:ontologyVersion", element: createElement(Destination) }),
  ) }]);
  try {
    await act(async () => {
      root.render(withWorkspace(createElement(RouterProvider, { router }), router));
      await Promise.resolve();
    });
    expect(host.textContent).toContain(expected);
    expect(host.querySelector("a")?.getAttribute("href")).toContain(reference.split("@").at(-1));
    expect(host.textContent).not.toContain("Internal commit subject");
    expect(host.textContent).not.toContain("@aaaa");
    expect(host.textContent).not.toContain("@bbbb");
    // The destination reads the project menu, so navigation must select the bound project first.
    act(() => { host.querySelector("a")?.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, button: 0 })); });
    expect(host.textContent).toBe(`bound-project ${reference.split("@").at(-1) ?? ""}`);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    router.dispose();
    vi.unstubAllGlobals();
  }
});
