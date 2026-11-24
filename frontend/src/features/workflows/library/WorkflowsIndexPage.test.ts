// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import WorkflowsIndexPage from "./WorkflowsIndexPage";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "fictional-project" }) }));
vi.mock("../../threads/prepare", () => ({ useHerePath: () => "/workflows", useThreadPreparation: () => ({ prepare: vi.fn() }), useNewThread: () => ({ status: "may", decision: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" } }) }));

// Spec: WA-10 and ADR-0039 allow two Workflows tabs together; each New section must
// have its own accessible heading, so its reference cannot resolve into the other pane.
it("names two mounted Workflows sections with their own distinct headings", () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  try {
    act(() => {
      root.render(createElement(MemoryRouter, null, createElement(WorkflowsIndexPage), createElement(WorkflowsIndexPage)));
    });
    const sections = [...host.querySelectorAll("section[aria-labelledby]")];
    expect(sections).toHaveLength(2);
    const ids = sections.map((section) => {
      const id = section.getAttribute("aria-labelledby");
      expect(id).toBeTruthy();
      expect(document.getElementById(id ?? "")).toBe(section.querySelector("h3"));
      expect(section.querySelector("h3")?.textContent).toBe("workflows.index.new");
      return id;
    });
    expect(new Set(ids).size).toBe(2);
  } finally {
    act(() => { root.unmount(); });
    host.remove();
    vi.unstubAllGlobals();
  }
});
