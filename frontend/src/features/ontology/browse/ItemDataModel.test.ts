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
// it shows, read for that version alone (S2 review B2), in the Data model page's viewer. Fictional terms only.
vi.mock("../../../api/content/typePresentations", () => ({ listItemTerms: vi.fn() }));
// The code view: what it shows.
vi.mock("../../../ui/content/source/monaco/MonacoSource", () => ({
  default: ({ value }: { value: string }) => createElement("pre", { "data-testid": "turtle" }, value),
}));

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
    reference: REFERENCE,
    terms: [card("Bird"), card("Wren", ["Bird"])],
    namespaces: [],
  });
  await act(async () => {
    root.render(createElement(ItemDataModel, { item }));
    await Promise.resolve();
  });
  await vi.waitFor(() => {
    expect(container.textContent).toContain("Wren");
  });
  expect(vi.mocked(listItemTerms).mock.calls.map(([reference]) => reference)).toEqual([REFERENCE]);
  expect(container.textContent).toContain("Bird");
});

it("says a parent another module may declare is not in this graph, never that the project lacks it", async () => {
  // Spec: S2 review B1 (orchestrator, 21 Dec): the page reads one graph alone, so a parent it does not declare reads as
  // what is known, "not in this graph"; whether another of the project's modules declares it is not known here.
  vi.mocked(listItemTerms).mockResolvedValue({ reference: REFERENCE, terms: [card("Wren", ["Bird"])], namespaces: [] });
  await act(async () => {
    root.render(createElement(ItemDataModel, { item }));
    await Promise.resolve();
  });
  await vi.waitFor(() => {
    expect(container.querySelector(`[title="${EX}Bird"]`)).not.toBeNull();
  });
  expect(container.textContent).toContain(i18n.t("ontologyViewer.notInGraph"));
  expect(container.textContent).not.toContain(i18n.t("ontologyViewer.notHeld"));
  act(() => {
    container.querySelector<HTMLElement>(`[title="${EX}Bird"]`)?.click();
  });
  expect(container.textContent).toContain(
    "This graph names this term as a parent but does not declare it, so only its address is shown here.",
  );
  expect(container.textContent).not.toContain(i18n.t("ontologyViewer.notHeldDetail"));
});

const shown = async (version: ItemVersion) => {
  await act(async () => {
    root.render(createElement(ItemDataModel, { item: version }));
    await Promise.resolve();
  });
};

// Spec: the orchestrator, 21 Dec (S2 walk and review): the view opens on the first kind of term the graph declares, and
// says where a graph's text is when its terms do not show it. Which text answers which case:
const NOTES = [
  { graph: "a module whose terms are all individuals", kind: "ontology_module", terms: ["Noon"], note: null },
  { graph: "a shapes graph with terms", kind: "shapes", terms: ["Noon"], note: "ontologyViewer.shapesUnderTurtle" },
  { graph: "a shapes graph without terms", kind: "shapes", terms: [], note: "ontologyViewer.shapesWithoutTerms" },
  { graph: "a module without terms", kind: "ontology_module", terms: [], note: "ontologyViewer.noTermsInGraph" },
  { graph: "a module declaring only the root", kind: "ontology_module", terms: ["owl:Thing"], note: null },
] as const;

it.each(NOTES)("opens $graph where it has terms, and says what it must", async ({ kind, terms, note }) => {
  vi.mocked(listItemTerms).mockResolvedValue({
    reference: REFERENCE,
    terms: terms.map((name) =>
      name === "owl:Thing"
        ? { ...card("Thing"), iri: "http://www.w3.org/2002/07/owl#Thing" }
        : { ...card(name), kind: "individual" },
    ),
    namespaces: [],
  });
  await shown({ ...item, kind });
  await vi.waitFor(() => {
    expect(container.textContent).not.toContain(i18n.t("ontologyViewer.loading"));
  });
  for (const name of terms.filter((each) => each !== "owl:Thing")) expect(container.textContent).toContain(name);
  const notes = NOTES.flatMap((each) => (each.note === null ? [] : [i18n.t(each.note)]));
  expect(notes.filter((text) => container.textContent.includes(text))).toEqual(note === null ? [] : [i18n.t(note)]);
});

it("keeps the stored Turtle in reach when its terms cannot be read", async () => {
  vi.mocked(listItemTerms).mockRejectedValue(new Error("The terms cannot be read."));
  await shown({ ...item, text: "e:Wren a owl:Class ." });
  await vi.waitFor(() => {
    expect(container.querySelector('[data-testid="turtle"]')?.textContent).toBe("e:Wren a owl:Class .");
  });
});
