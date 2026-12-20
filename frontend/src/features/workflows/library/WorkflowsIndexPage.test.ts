// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import WorkflowsIndexPage from "./WorkflowsIndexPage";

const newThread = vi.hoisted((): { current: unknown } => ({
  current: { status: "may", decision: { refusal: null, concern: null, remedy: null, projectId: "fictional-project" } },
}));
const prepare = vi.hoisted(() => vi.fn());
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }),
}));
vi.mock("../../../projects/projectContext", () => ({
  useProjects: () => ({ selectedProjectId: "fictional-project" }),
}));
vi.mock("../../threads/prepare", () => ({
  useHerePath: () => "/workflows",
  useThreadPreparation: () => ({ prepare }),
  useNewThread: () => newThread.current,
}));
vi.mock("./WorkflowLibrary", () => ({
  default: ({ projectId }: { projectId: string }) => createElement("ul", { "data-testid": "workflow-list" }, projectId),
}));

function rendered(): { host: HTMLElement; done: () => void } {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  const host = document.createElement("div");
  document.body.append(host);
  const root = createRoot(host);
  act(() => {
    root.render(createElement(MemoryRouter, null, createElement(WorkflowsIndexPage)));
  });
  return {
    host,
    done: () => {
      act(() => {
        root.unmount();
      });
      host.remove();
      vi.unstubAllGlobals();
    },
  };
}

// Spec: #275: the project's Workflows take the page; what can be made new waits behind one "New" menu until asked for,
// and choosing one prepares it in the Thread view (F37).
it("leads with the project's Workflows and keeps making something new behind one New menu", () => {
  const { host, done } = rendered();
  try {
    expect(host.querySelector("[data-testid=workflow-list]")?.textContent).toBe("fictional-project");
    expect(host.querySelectorAll("[role=menuitem]")).toHaveLength(0);
    const trigger = host.querySelector<HTMLButtonElement>("button[aria-haspopup=menu]");
    expect(trigger?.textContent).toBe("workflows.index.new");
    act(() => {
      trigger?.click();
    });
    const items = [...host.querySelectorAll<HTMLButtonElement>("[role=menuitem]")];
    expect(items.map((item) => item.textContent)).toContain("authoring.library.new.steps");
    act(() => {
      items.find((item) => item.textContent === "authoring.library.new.steps")?.click();
    });
    expect(prepare).toHaveBeenCalledWith(
      expect.objectContaining({ kind: "author", projectId: "fictional-project", itemKind: "step" }),
    );
  } finally {
    done();
  }
});

// Spec: GS-8 and the image review of 25 Nov (E2-V1): a person who may not propose changes reads once that making
// something new needs the permission, on the one New button, not a lock on each item.
it("says once that making something new needs the permission the person lacks (E2-V1)", () => {
  newThread.current = {
    status: "notPermitted",
    decision: {
      refusal: "missing_permission",
      concern: "viewer",
      remedy: { needs: "propose", holders: [], deciders: ["Fictional Curator"], canRequest: false },
      projectId: "fictional-project",
    },
  };
  const { host, done } = rendered();
  try {
    expect(host.querySelector("button[aria-haspopup=menu]")).toBeNull();
    const locked = [...host.querySelectorAll("button[aria-disabled=true]")];
    expect(locked.map((button) => button.textContent)).toEqual(["workflows.index.new"]);
    act(() => {
      (locked[0] as HTMLButtonElement).click();
    });
    expect(host.textContent.split("refusals.blocked.canAdd")).toHaveLength(2);
  } finally {
    done();
  }
});
