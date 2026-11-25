// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import WorkflowsIndexPage from "./WorkflowsIndexPage";

const newThread = vi.hoisted((): { current: unknown } => ({ current: { status: "may", decision: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" } } }));
vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string, values?: { action?: string }) => (values?.action === undefined ? key : `${key}(${values.action})`), i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "fictional-project" }) }));
vi.mock("../../threads/prepare", () => ({ useHerePath: () => "/workflows", useThreadPreparation: () => ({ prepare: vi.fn() }), useNewThread: () => newThread.current }));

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

// Spec: GS-8 and the image review of 25 Nov (E2-V1): a person who may not propose changes reads one sentence for all
// the new items, naming the permission and who can give it, not a lock on each.
it("says once that making something new needs the permission the person lacks (E2-V1)", () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  newThread.current = {
    status: "notPermitted",
    decision: { refusal: "missing_permission", concern: "viewer", remedy: { needs: "propose", holders: [], deciders: ["Fictional Curator"], canRequest: false }, projectId: "fictional-project" },
  };
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    act(() => { root.render(createElement(MemoryRouter, null, createElement(WorkflowsIndexPage))); });
    expect(host.querySelectorAll("section button")).toHaveLength(0);
    expect(host.textContent.split("refusals.blocked.needFor(workflows.index.making)")).toHaveLength(2);
    expect(host.textContent.split("refusals.blocked.canAdd")).toHaveLength(2);
  } finally {
    act(() => { root.unmount(); });
    vi.unstubAllGlobals();
  }
});
