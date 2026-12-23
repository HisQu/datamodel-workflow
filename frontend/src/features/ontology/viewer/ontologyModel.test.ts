import { describe, expect, it } from "vitest";
import type { OntologyTermListing, TermCard } from "../../../api/content/ontologyApi";
import { buildOntologyViewerModel, narrowedTree, orderedLabels } from "./ontologyModel";
import { ONTOLOGY_ROOT_IRIS } from "./types";

const EX = "http://example.invalid/fictional#";

function card(name: string, kind: TermCard["kind"], parents: string[] = []): TermCard {
  return {
    iri: `${EX}${name}`,
    kind,
    labels: [{ text: name, language: "en" }],
    definitions: [],
    parents: parents.map((parent) => `${EX}${parent}`),
    domain: [],
    range: [],
    module: "m@1",
    deprecated: false,
    replacedBy: [],
  };
}

function listing(terms: TermCard[]): OntologyTermListing {
  return { version: "c@1", modules: [], terms, namespaces: [], upstreamRepositories: [] };
}

const childrenOf = (entities: { iri: string; children: string[] }[], iri: string) =>
  entities.find((entity) => entity.iri === iri)?.children.toSorted();

describe("buildOntologyViewerModel", () => {
  it("hangs each term below its parents of the same kind, an undeclared parent as a stub not held, the rest below the root", () => {
    const model = buildOntologyViewerModel(
      listing([
        card("Person", "class"),
        card("Monk", "class", ["Person", "External"]),
        card("Abbot", "class", ["Monk"]),
        card("livesIn", "object_property", ["Person"]),
        card("gerold", "individual"),
      ]),
      "en",
    );
    const classes = model.entitiesByType.classes;

    expect(classes[0]?.iri).toBe(ONTOLOGY_ROOT_IRIS.classes);
    // Spec (D12, package ontology-imports): a parent no module declares, such as prov:Entity while PROV-O is not
    // held, stays a parent: a stub marked not held, below the root.
    expect(childrenOf(classes, ONTOLOGY_ROOT_IRIS.classes)).toEqual([`${EX}External`, `${EX}Person`]);
    expect(childrenOf(classes, `${EX}Person`)).toEqual([`${EX}Monk`]);
    expect(childrenOf(classes, `${EX}External`)).toEqual([`${EX}Monk`]);
    expect(classes.find((entity) => entity.iri === `${EX}Monk`)?.parents).toEqual([`${EX}Person`, `${EX}External`]);
    expect(classes.find((entity) => entity.iri === `${EX}External`)?.undeclared).toBe("notHeld");
    // A parent declared as another kind (a class named as a property's parent) is no stub in the property tree.
    expect(childrenOf(model.entitiesByType.objectProperties, ONTOLOGY_ROOT_IRIS.objectProperties)).toEqual([
      `${EX}livesIn`,
    ]);
    expect(childrenOf(model.entitiesByType.individuals, ONTOLOGY_ROOT_IRIS.individuals)).toEqual([`${EX}gerold`]);
    expect(model.entitiesByType.dataProperties.map((entity) => entity.iri)).toEqual([
      ONTOLOGY_ROOT_IRIS.dataProperties,
    ]);
  });

  // Spec: F29 (orchestrator, 10 Dec) and IM-DATA-MODEL: a term's definition shows in the viewer's language first,
  // falls back to English, and keeps the other languages its modules give.
  it("shows a term's definitions in the viewer's language first, with English as the fallback", () => {
    const monk: TermCard = {
      ...card("Monk", "class"),
      definitions: [
        { text: "A member of a religious order.", language: "en" },
        { text: "Ein Ordensangehöriger.", language: "de" },
      ],
    };
    const definitionIn = (language: string) =>
      buildOntologyViewerModel(listing([monk]), language).entitiesByType.classes.find(
        (entity) => entity.iri === monk.iri,
      )?.definition;

    expect(definitionIn("de")).toEqual([
      { value: "Ein Ordensangehöriger.", language: "de" },
      { value: "A member of a religious order.", language: "en" },
    ]);
    expect(definitionIn("fr")?.[0]).toEqual({ value: "A member of a religious order.", language: "en" });
  });

  it("never marks a parent as not held when another module of the version declares it", () => {
    // Spec (D12; Sol review of 10 Dec): one module shown alone, its parent declared in another module the version
    // holds. The parent is no stub, and the term sits below the root, as it did before D12.
    const monk = card("Monk", "class", ["Person"]);
    const model = buildOntologyViewerModel(listing([monk]), "en", { whole: listing([card("Person", "class"), monk]) });
    const classes = model.entitiesByType.classes;

    expect(classes.some((entity) => entity.undeclared !== undefined)).toBe(false);
    expect(childrenOf(classes, ONTOLOGY_ROOT_IRIS.classes)).toEqual([`${EX}Monk`]);
  });

  it("keeps terms in a cycle of parents reachable from the root", () => {
    const model = buildOntologyViewerModel(listing([card("A", "class", ["B"]), card("B", "class", ["A"])]), "en");
    const rootChildren = childrenOf(model.entitiesByType.classes, ONTOLOGY_ROOT_IRIS.classes) ?? [];

    expect(rootChildren).toHaveLength(1);
    expect([`${EX}A`, `${EX}B`]).toContain(rootChildren[0]);
  });

  it("does not repeat an explicit owl:Thing parent or the root itself", () => {
    const thing = ONTOLOGY_ROOT_IRIS.classes;
    const person = { ...card("Person", "class"), parents: [thing] };
    const model = buildOntologyViewerModel(listing([person, { ...card("Thing", "class"), iri: thing }]), "en");

    expect(model.entitiesByType.classes.map((entity) => entity.iri)).toEqual([thing, `${EX}Person`]);
    expect(childrenOf(model.entitiesByType.classes, thing)).toEqual([`${EX}Person`]);
  });
});

describe("orderedLabels", () => {
  it("puts the user's language first, then English, then untagged labels", () => {
    const labels = [
      { text: "Mönch", language: "de" },
      { text: "Monk", language: "en-GB" },
      { text: "monachus", language: null },
      { text: "moine", language: "fr" },
    ];

    expect(orderedLabels(labels, "de-DE").map((label) => label.value)).toEqual(["Mönch", "Monk", "monachus", "moine"]);
    expect(orderedLabels(labels, "fr").map((label) => label.value)).toEqual(["moine", "Monk", "monachus", "Mönch"]);
  });
});

// Spec: #240: a change set's terms show in the existing hierarchy, placed by their ancestors, not as raw triples.
describe("narrowedTree", () => {
  const classes = buildOntologyViewerModel(
    listing([
      card("Person", "class"),
      card("Monk", "class", ["Person"]),
      card("Abbot", "class", ["Monk"]),
      card("Nun", "class", ["Person"]),
      card("Abbey", "class"),
    ]),
    "en",
  ).entitiesByType.classes;

  it("keeps the changed terms, their ancestors and the root, and only the children that stay", () => {
    const tree = narrowedTree(classes, new Set([`${EX}Abbot`, `${EX}Abbey`]));
    expect(tree.map((entity) => entity.iri).toSorted()).toEqual(
      [ONTOLOGY_ROOT_IRIS.classes, `${EX}Abbey`, `${EX}Abbot`, `${EX}Monk`, `${EX}Person`].toSorted(),
    );
    expect(childrenOf(tree, `${EX}Person`)).toEqual([`${EX}Monk`]);
    expect(childrenOf(tree, ONTOLOGY_ROOT_IRIS.classes)).toEqual([`${EX}Abbey`, `${EX}Person`]);
    // is empty when no changed term is of this kind.
    expect(narrowedTree(classes, new Set([`${EX}livesIn`]))).toEqual([]);
  });

  it("keeps the root that holds a cycle of parents, so a term in it still shows", () => {
    const cycle = buildOntologyViewerModel(
      listing([card("Alpha", "class", ["Beta"]), card("Beta", "class", ["Alpha"])]),
      "en",
    ).entitiesByType.classes;
    const tree = narrowedTree(cycle, new Set([`${EX}Alpha`]));
    expect(tree.some((entity) => entity.iri === ONTOLOGY_ROOT_IRIS.classes)).toBe(true);
    expect(childrenOf(tree, ONTOLOGY_ROOT_IRIS.classes)?.length).toBe(1);
  });
});
