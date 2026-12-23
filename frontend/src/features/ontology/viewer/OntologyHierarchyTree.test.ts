// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it } from "vitest";
import { readStoredStringSet } from "../../../shared/storage/storedStringSet";
import OntologyHierarchyTree from "./OntologyHierarchyTree";
import { ONTOLOGY_ROOT_IRIS, type OntologyEntity, type OntologyEntityType } from "./types";

const EX = "https://example.invalid/birds#";
const entity = (iri: string, type: OntologyEntityType, parents: string[]): OntologyEntity => ({
  iri,
  type,
  label: [],
  definition: [],
  parents,
  children: [],
  domain: [],
  range: [],
});

it("keeps each kind of term's open branches under its own key when a person changes tabs", () => {
  // Spec: S2 review 2 (the orchestrator, 21 Dec): open branches jumped from one tab to another; the tree wrote the
  // tab it left's branches into the next tab's key. Fictional terms only.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  window.localStorage.clear();
  const root = createRoot(document.createElement("div"));
  const tree = (type: OntologyEntityType, entities: OntologyEntity[]) =>
    createElement(OntologyHierarchyTree, {
      entities,
      entityType: type,
      selectedIri: null,
      storageKey: `fictional:${type}:expanded`,
      onSelect: () => undefined,
      failingIris: null,
      t: (key) => key,
    });
  const bird = entity(`${EX}Bird`, "classes", [ONTOLOGY_ROOT_IRIS.classes]);
  act(() => {
    root.render(tree("classes", [entity(ONTOLOGY_ROOT_IRIS.classes, "classes", []), bird]));
  });
  act(() => {
    root.render(tree("objectProperties", [entity(ONTOLOGY_ROOT_IRIS.objectProperties, "objectProperties", [])]));
  });
  act(() => {
    root.unmount();
  });
  expect(readStoredStringSet("fictional:objectProperties:expanded")).toEqual(
    new Set([ONTOLOGY_ROOT_IRIS.objectProperties]),
  );
  expect(readStoredStringSet("fictional:classes:expanded")).toEqual(new Set([ONTOLOGY_ROOT_IRIS.classes]));
});
