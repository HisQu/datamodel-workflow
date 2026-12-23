import type { OntologyTermListing, TermCard, TermKind, TermLabel } from "../../../api/content/ontologyApi";
import {
  ONTOLOGY_ENTITY_TYPES,
  ONTOLOGY_ROOT_IRIS,
  type LocalizedValue,
  type OntologyEntity,
  type OntologyEntityType,
  type OntologyViewerModel,
} from "./types";

/**
 * The viewer's model from the server's term cards: one tree per kind of term.
 *
 * Each tree hangs below its root (owl:Thing, the top properties, or a grouping root). A
 * term is placed below each of its parents; a parent no module of the version declares is a
 * stub marked as not held, below the root, so a class keeps the parents its ontology gives it
 * (prov:Entity, p-plan:Step) while their vocabulary is missing; once the project holds it, the
 * parent is a term with its own labels and definition. A term with no parent sits directly
 * below the root, and so does a term caught in a cycle of parents that never reaches the
 * root, so every term can be found in its tree.
 */

const ENTITY_TYPE_OF_KIND: Record<TermKind, OntologyEntityType> = {
  class: "classes",
  object_property: "objectProperties",
  datatype_property: "dataProperties",
  annotation_property: "annotationProperties",
  individual: "individuals",
};

export function entityTypeOfKind(kind: TermKind): OntologyEntityType {
  return ENTITY_TYPE_OF_KIND[kind];
}

/** What a listing is read against: `whole`, the listing of every module the version sees, so a parent it declares is
 * held even when the listing shows only one module or a slice; or `oneGraph`, one graph read alone (an item version's
 * page, #287), which cannot know whether another graph declares a parent. */
export type ListingScope = { readonly whole: Listed } | "oneGraph";
/** The version shown and its terms: a model version's listing, or one item version's graph. */
type Listed = Pick<OntologyTermListing, "version" | "terms">;

export function buildOntologyViewerModel(
  listing: Listed,
  preferredLanguage: string,
  scope: ListingScope = { whole: listing },
): OntologyViewerModel {
  const declaredAnywhere = new Set((scope === "oneGraph" ? listing : scope.whole).terms.map((term) => term.iri));
  const undeclared = scope === "oneGraph" ? "notInGraph" : "notHeld";
  const entitiesByType = Object.fromEntries(
    ONTOLOGY_ENTITY_TYPES.map((type) => [
      type,
      buildTree(
        type,
        listing.terms.filter((term) => entityTypeOfKind(term.kind) === type),
        preferredLanguage,
        declaredAnywhere,
        undeclared,
      ),
    ]),
  ) as Record<OntologyEntityType, OntologyEntity[]>;
  return { source: { version: listing.version }, entitiesByType };
}

function buildTree(
  type: OntologyEntityType,
  terms: readonly TermCard[],
  preferredLanguage: string,
  declaredAnywhere: ReadonlySet<string>,
  undeclared: NonNullable<OntologyEntity["undeclared"]>,
): OntologyEntity[] {
  const rootIri = ONTOLOGY_ROOT_IRIS[type];
  const declared = new Set(terms.map((term) => term.iri));
  const entities = new Map<string, OntologyEntity>(
    terms
      .filter((term) => term.iri !== rootIri)
      .map((term) => [
        term.iri,
        {
          iri: term.iri,
          type,
          label: orderedLabels(term.labels, preferredLanguage),
          definition: orderedLabels(term.definitions, preferredLanguage),
          // A parent declared as another kind of term belongs to another tree.
          parents: term.parents.filter(
            (parent) =>
              parent !== term.iri && (declared.has(parent) || parent === rootIri || !declaredAnywhere.has(parent)),
          ),
          children: [],
          domain: [...term.domain],
          range: [...term.range],
          deprecated: term.deprecated,
          replacedBy: term.replacedBy,
        },
      ]),
  );
  for (const parent of new Set(terms.flatMap((term) => term.parents))) {
    if (declaredAnywhere.has(parent) || parent === rootIri) continue;
    entities.set(parent, {
      iri: parent,
      type,
      label: [],
      definition: [],
      parents: [],
      children: [],
      domain: [],
      range: [],
      undeclared,
    });
  }
  const root: OntologyEntity = {
    iri: rootIri,
    type,
    label: [],
    definition: [],
    parents: [],
    children: [],
    domain: [],
    range: [],
  };
  for (const entity of entities.values()) {
    const parents = entity.parents.filter((parent) => parent !== rootIri);
    if (parents.length === 0) {
      root.children.push(entity.iri);
    }
    for (const parent of parents) {
      entities.get(parent)?.children.push(entity.iri);
    }
  }
  const reachable = reachableFrom(root, entities);
  for (const entity of entities.values()) {
    if (!reachable.has(entity.iri)) {
      root.children.push(entity.iri);
      reachable.add(entity.iri);
      reachableFrom(entity, entities).forEach((iri) => reachable.add(iri));
    }
  }
  return [root, ...entities.values()];
}

function reachableFrom(start: OntologyEntity, entities: ReadonlyMap<string, OntologyEntity>): Set<string> {
  const reached = new Set<string>();
  const pending = [...start.children];
  for (let iri = pending.pop(); iri !== undefined; iri = pending.pop()) {
    if (reached.has(iri)) {
      continue;
    }
    reached.add(iri);
    pending.push(...(entities.get(iri)?.children ?? []));
  }
  return reached;
}

/** Labels in the user's language first, then English, then without a language, then the rest. */
export function orderedLabels(labels: readonly TermLabel[], preferredLanguage: string): LocalizedValue[] {
  const rank = (label: TermLabel): number => {
    const language = label.language?.toLowerCase() ?? null;
    if (language !== null && primaryLanguage(language) === primaryLanguage(preferredLanguage)) {
      return 0;
    }
    if (language !== null && primaryLanguage(language) === "en") {
      return 1;
    }
    return language === null ? 2 : 3;
  };
  return [...labels]
    .sort((left, right) => rank(left) - rank(right))
    .map((label) =>
      label.language === null ? { value: label.text } : { value: label.text, language: label.language },
    );
}

function primaryLanguage(tag: string): string {
  return tag.toLowerCase().split("-")[0] ?? tag;
}

/**
 * One kind's tree narrowed to `iris` and the ancestors that place them (#240: a change shows in the existing hierarchy):
 * the root, those terms and their parents up to it, each keeping only children that stay. Empty if none of `iris` is here.
 */
export function narrowedTree(entities: readonly OntologyEntity[], iris: ReadonlySet<string>): OntologyEntity[] {
  const kept = new Set<string>();
  const pending = entities.filter((entity) => iris.has(entity.iri)).map((entity) => entity.iri);
  if (pending.length === 0) return [];
  for (let iri = pending.pop(); iri !== undefined; iri = pending.pop()) {
    if (kept.has(iri)) continue;
    kept.add(iri);
    // Where the tree hangs it: below its declared parents, or below the root for a term with none or caught in a cycle.
    pending.push(...entities.filter((other) => other.children.includes(iri)).map((other) => other.iri));
  }
  return entities
    .filter((entity) => kept.has(entity.iri))
    .map((entity) => ({ ...entity, children: entity.children.filter((child) => kept.has(child)) }));
}
