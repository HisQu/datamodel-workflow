// @vitest-environment happy-dom
import { act, createElement, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { RegestView } from "../../../../api/knowledgeData/regestApi";
import i18n from "../../../../i18n";
import ProjectedRegest from "./ProjectedRegest";

// Keep the real projected item and ABox row/term presentation; source-text rendering
// and the header are separate witnesses, not required to choose a graph relation.
vi.mock("../parts/DocumentParts", () => ({ default: ({ asides }: { asides: ReadonlyMap<string, ReactNode> }) => [...asides.values()] }));
vi.mock("./RegestHeader", () => ({ default: () => null }));

it("preserves graph labels, literal and blank-node values, and selects a blank-node relation", async () => {
  // Spec: accepted shared-row contract, 6 Nov: presentation reuse must retain graph
  // identity/navigation and existing values, without inventing a data-model version.
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  localStorage.clear();
  await i18n.changeLanguage("en");
  const member = (predicate: string, object: RegestView["triples"][number]["object"]) => ({ subject: { value: "urn:claim" }, predicate: { value: predicate }, object });
  const view: RegestView = {
    sources: [], triples: [],
    labels: [["urn:words", "Wording"], ["urn:term", "Category"], ["urn:known", "Known term"], ["urn:ref", "Reference"], ["_:child", "Blank witness"]],
    nodes: [
      { key: "urn:claim", label: null, roles: ["statement"], classes: [], anchors: [], members: [
        member("urn:words", { lexical_form: "Fictional words", datatype: { value: "http://www.w3.org/2001/XMLSchema#string" }, language: null }),
        member("urn:term", { value: "urn:known" }), member("urn:ref", { label: "child" }),
      ] },
      { key: "_:child", label: null, roles: ["part"], classes: [], anchors: [], members: [] },
    ],
    relations: [{ source: "urn:claim", target: "_:child", predicate: "urn:ref", label: "Reference" }],
  };
  const host = document.createElement("div"), root = createRoot(host);
  try {
    await act(async () => { root.render(createElement(ProjectedRegest, { view: { views: [{ source: null, view }] }, document: { ref: { documentId: "fictional", version: "version" }, metadata: {} }, annotations: null, askInProject: undefined, askWith: null })); });
    expect([...host.querySelectorAll("dt")].map((row) => row.textContent)).toEqual(["Wording", "Category", "Reference"]);
    expect([...host.querySelectorAll("dd")].map((row) => row.textContent)).toEqual(["Fictional words", "Known term", "Blank witness"]);
    expect(host.querySelectorAll("dl a")).toHaveLength(0); // No guessed term-version links.
    const claim = host.querySelector('[data-statements="urn:claim"]');
    const choose = claim?.querySelector<HTMLButtonElement>("p button");
    expect(choose?.textContent).toBe("#2");
    await act(async () => { choose?.click(); });
    expect(host.querySelector('[data-statements="_:child"] > button')?.getAttribute("aria-pressed")).toBe("true");
  } finally {
    await act(async () => { root.unmount(); });
    localStorage.clear();
  }
});
