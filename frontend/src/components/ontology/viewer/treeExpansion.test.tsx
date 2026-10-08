import React from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import OntologyHierarchyTree from "./OntologyHierarchyTree";
import OntologyRelationTree from "./OntologyRelationTree";
import { ONTOLOGY_ROOT_IRIS, OntologyEntity } from "./types";

const rootIri = ONTOLOGY_ROOT_IRIS.classes;
const root: OntologyEntity = {
  iri: rootIri, type: "classes", label: [{ value: "Thing" }], definition: [],
  parents: [], children: ["urn:child"], domain: [], range: [],
};
const child: OntologyEntity = {
  iri: "urn:child", type: "classes", label: [{ value: "Child" }], definition: [],
  parents: [rootIri], children: [], domain: [], range: [],
};
const property: OntologyEntity = {
  iri: "urn:property", type: "objectProperties", label: [{ value: "connects" }], definition: [],
  parents: [], children: [], domain: [], range: [],
};
const t = (key: string, options?: Record<string, unknown>) => `${key}:${options?.name ?? ""}`;

beforeEach(() => {
  window.localStorage.clear();
  HTMLElement.prototype.scrollIntoView = jest.fn();
});

test("hierarchy keeps ancestor reveal and persists expansion per storage scope", () => {
  const props = { entities: [root, child], entityType: "classes" as const,
    selectedIri: null, onSelect: jest.fn(), t };
  const view = render(<OntologyHierarchyTree {...props} storageKey="first" />);
  expect(screen.getByRole("button", { name: "Child" })).toBeTruthy();
  const collapse = screen.getByRole("button", { name: "ontologyViewer.collapseEntity:Thing" });
  expect(collapse.getAttribute("aria-expanded")).toBe("true");
  fireEvent.click(collapse);
  expect(props.onSelect).toHaveBeenCalledWith(rootIri);
  expect(screen.queryByRole("button", { name: "Child" })).toBeNull();
  expect(screen.getByRole("button", { name: "ontologyViewer.expandEntity:Thing" }).getAttribute("aria-expanded")).toBe("false");
  expect(JSON.parse(window.localStorage.getItem("first")!)).not.toContain(rootIri);

  view.rerender(<OntologyHierarchyTree {...props} storageKey="second" />);
  expect(screen.getByRole("button", { name: "Child" })).toBeTruthy();
  expect(JSON.parse(window.localStorage.getItem("second")!)).toContain(rootIri);
  view.rerender(<OntologyHierarchyTree {...props} storageKey="first" />);
  expect(screen.getByRole("button", { name: "Child" })).toBeTruthy();
  view.rerender(<OntologyHierarchyTree {...props} storageKey="first" selectedIri={child.iri} />);
  expect(screen.getByRole("button", { name: "Child" })).toBeTruthy();
});

test("manual subclass expansion preserves viewport; a new selection scrolls only if needed", () => {
  const scroll = HTMLElement.prototype.scrollIntoView as jest.Mock;
  const props = { entities: [root, child], entityType: "classes" as const,
    onSelect: jest.fn(), t, storageKey: "viewport" };
  const view = render(<OntologyHierarchyTree {...props} selectedIri={rootIri} />);
  expect(scroll).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.collapseEntity:Thing" }));
  fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.expandEntity:Thing" }));
  expect(props.onSelect).toHaveBeenLastCalledWith(rootIri);
  expect(scroll).toHaveBeenCalledTimes(1);

  view.rerender(<OntologyHierarchyTree {...props} selectedIri={child.iri} />);
  expect(scroll).toHaveBeenCalledTimes(2);
  expect(scroll).toHaveBeenLastCalledWith({ block: "nearest", inline: "nearest" });
  fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.collapseEntity:Thing" }));
  fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.expandEntity:Thing" }));
  expect(scroll).toHaveBeenCalledTimes(2);
});

test("relation expansion survives remount, isolates scopes and recovers malformed storage", () => {
  const relation = { sourceIri: rootIri, propertyIri: property.iri,
    propertyType: "objectProperties" as const, targetIri: child.iri };
  const props = { rootEntities: [root], entitiesByIri: new Map([root, child, property].map(entity => [entity.iri, entity])),
    relationsBySource: new Map([[rootIri, [relation]]]), selectedIri: null,
    onSelect: jest.fn(), t };
  window.localStorage.setItem("bad", "{broken");
  const utils = render(<OntologyRelationTree {...props} storageKey="bad" />);
  expect(screen.queryByRole("button", { name: "Child" })).toBeNull();
  const expand = screen.getByRole("button", { name: "ontologyViewer.expandEntity:Thing" });
  expand.focus();
  userEvent.keyboard("{Enter}");
  expect(screen.getByRole("button", { name: "Child" })).toBeTruthy();
  expect(screen.queryByRole("button", { name: "ontologyViewer.expandEntity:Child" })).toBeNull();
  expect(JSON.parse(window.localStorage.getItem("bad")!)).toContain(JSON.stringify([rootIri]));

  utils.unmount();
  const { rerender } = render(<OntologyRelationTree {...props} storageKey="bad" />);
  expect(screen.getByRole("button", { name: "Child" })).toBeTruthy();
  rerender(<OntologyRelationTree {...props} storageKey="fresh" />);
  expect(screen.queryByRole("button", { name: "Child" })).toBeNull();
  expect(JSON.parse(window.localStorage.getItem("fresh")!)).toEqual([]);
});

test("storage access failures leave tree expansion usable", () => {
  const get = jest.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("denied"); });
  const set = jest.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("denied"); });
  try {
    render(<OntologyHierarchyTree entities={[root, child]} entityType="classes" selectedIri={null}
      storageKey="denied" onSelect={jest.fn()} t={t} />);
    expect(screen.getByRole("button", { name: "Child" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.collapseEntity:Thing" }));
    expect(screen.queryByRole("button", { name: "Child" })).toBeNull();
  } finally {
    get.mockRestore();
    set.mockRestore();
  }
});

test("a highlighted descendant reveals ancestors after a scope change without reopening a manual collapse", () => {
  const parent: OntologyEntity = { ...child, iri: "urn:parent", label: [{ value: "Parent" }], children: ["urn:leaf"] };
  const leaf: OntologyEntity = { ...child, iri: "urn:leaf", label: [{ value: "Leaf" }], parents: [parent.iri] };
  const scopedRoot = { ...root, children: [parent.iri] };
  window.localStorage.setItem("scope-b", "[]");
  const props = { entities: [scopedRoot, parent, leaf], entityType: "classes" as const,
    selectedIri: null, highlightedIris: new Set([leaf.iri]), storageKey: "scope-a",
    onSelect: jest.fn(), t };
  const view = render(<OntologyHierarchyTree {...props} />);
  expect(screen.getByRole("button", { name: "Leaf" })).toBeTruthy();
  view.rerender(<OntologyHierarchyTree {...props} storageKey="scope-b" />);
  expect(screen.getByRole("button", { name: "Leaf" })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "ontologyViewer.collapseEntity:Parent" }));
  expect(screen.queryByRole("button", { name: "Leaf" })).toBeNull();
  view.rerender(<OntologyHierarchyTree {...props} storageKey="scope-b" />);
  expect(screen.queryByRole("button", { name: "Leaf" })).toBeNull();
});
