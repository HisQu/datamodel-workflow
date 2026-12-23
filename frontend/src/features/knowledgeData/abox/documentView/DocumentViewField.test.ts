// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { Decision } from "../../../../api/access/decisions";
import i18n from "../../../../i18n";
import DocumentViewField from "./DocumentViewField";

vi.mock("./documentViewChoice", async (original) => ({
  ...(await original<object>()),
  readDocumentViewChoice: () => Promise.resolve({ bound: "view", views: [{ itemId: "view", name: "Fictional view" }] }),
}));

it("shows a person who may not propose changes the bound view, read-only with why, and no form to ask", async () => {
  // Spec: document-view.md DV-2 and the orchestrator's settings round (24 Nov, after Johannes: "we need to stop being
  // so aggressive on nobody being actually able to use our platform"): reading the settings needs nothing more.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  const refused: Decision = {
    refusal: "missing_permission",
    concern: "viewer",
    projectId: "project",
    remedy: {
      needs: "propose_change",
      holders: [{ name: "Contributors", system: "contributors" }],
      deciders: ["Ada Fictional"],
      canRequest: true,
    },
  };
  const container = document.createElement("div");
  const root = createRoot(container);
  await act(async () => {
    root.render(
      createElement(MemoryRouter, null, createElement(DocumentViewField, { projectId: "project", decision: refused })),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });

  const select = container.querySelector<HTMLSelectElement>("select");
  expect(container.textContent).toContain("Document view");
  expect(select?.disabled).toBe(true);
  expect(select?.selectedOptions[0]?.textContent).toBe("Fictional view");
  const reason = container.querySelector(`[id="${select?.getAttribute("aria-describedby") ?? ""}"]`);
  expect(reason?.textContent).toMatch(/\S/);
  expect(container.querySelector("textarea")).toBeNull();
  expect(container.textContent).not.toContain("Ask for it");
  act(() => {
    root.unmount();
  });
});
