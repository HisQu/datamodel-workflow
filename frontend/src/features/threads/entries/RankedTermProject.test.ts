// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import { listOntologyTerms } from "../../../api/content/ontologyApi";
import i18n from "../../../i18n";
import { ToolValueBody } from "./ToolTurnEntries";

vi.mock("../../../projects/projectContext", () => ({ useProjects: () => ({ selectedProjectId: "other-project" }) }));
vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    overview: { projectId: "thread-project", bindings: { content_version: "collection@model" } },
  }),
}));
vi.mock("../../../api/content/ontologyApi", () => ({
  listOntologyTerms: vi.fn((projectId: string) =>
    Promise.resolve({
      terms: [
        {
          iri: "https://example.invalid/Benefice",
          labels: [{ language: "en", text: projectId === "thread-project" ? "Fictional benefice" : "Other meaning" }],
        },
      ],
      namespaces: [],
    }),
  ),
}));

// Spec: F102: a Thread's result keeps its bound project when the project menu changes.
it("reads ranked term labels from the Thread's model, independently of the project menu", async () => {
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
          createElement(ToolValueBody, {
            part: "matches",
            output: {
              output_kind: "value",
              value_kind: "item_refs",
              digest: "fictional",
              value: [{ ref: "https://example.invalid/Benefice", score: 0.8, label: null, refers_to: "term" }],
            },
          }),
        ),
      );
      await Promise.resolve();
    });
    expect(host.textContent).toContain("Fictional benefice");
    expect(listOntologyTerms).toHaveBeenCalledWith("thread-project", "model", null);
  } finally {
    act(() => {
      root.unmount();
    });
    vi.unstubAllGlobals();
  }
});
