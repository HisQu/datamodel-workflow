// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ItemVersion } from "../../../api/content/itemsApi";
import type { TermCard } from "../../../api/content/ontologyApi";
import { listItemTerms } from "../../../api/content/typePresentations";
import i18n from "../../../i18n";
import ItemDataModel from "./ItemDataModel";

// Spec: #287 and the design note's viewer contract (§3): an ontology module's page lists the terms of the exact version
// it shows, read for that version and that project, in the Data model page's viewer. Fictional terms only.
vi.mock("../../../api/content/typePresentations", () => ({ listItemTerms: vi.fn() }));

const EX = "https://example.invalid/birds#";
const REFERENCE = `fictional-birds@${"b".repeat(40)}`;
const card = (name: string, parents: string[] = []): TermCard => ({
  iri: `${EX}${name}`,
  kind: "class",
  labels: [{ text: name, language: "en" }],
  definitions: [],
  parents: parents.map((parent) => `${EX}${parent}`),
  domain: [],
  range: [],
  module: REFERENCE,
  deprecated: false,
  replacedBy: [],
});
const item = { reference: REFERENCE, name: "Fictional birds", text: "", textIsTurtle: true } as ItemVersion;

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

it("lists the terms of the exact version the page shows, below their parents", async () => {
  vi.mocked(listItemTerms).mockResolvedValue({
    version: `fictional@${"a".repeat(40)}`,
    modules: [],
    terms: [card("Bird"), card("Wren", ["Bird"])],
    namespaces: [],
    upstreamRepositories: [],
  });
  await act(async () => {
    root.render(createElement(ItemDataModel, { projectId: "fictional-project", item }));
    await Promise.resolve();
  });
  await vi.waitFor(() => {
    expect(container.textContent).toContain("Wren");
  });
  expect(vi.mocked(listItemTerms).mock.calls.map(([project, reference]) => [project, reference])).toEqual([
    ["fictional-project", REFERENCE],
  ]);
  expect(container.textContent).toContain("Bird");
});
