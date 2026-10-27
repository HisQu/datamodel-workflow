import { enumMembers, type ApiSchema } from "../apiSchema";
import { requestJson, withQuery } from "../http/httpClient";
import {
  readArray,
  readBoolean,
  readNullableInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import { readStringList } from "./contentDecoders";
import { CHECK_STATUSES, ITEM_KINDS, readCheckResults, type CheckResult, type CheckStatus, type ItemKind } from "./reviewDecoders";

/**
 * The project ontology at one model version (FR-MODEL-1, `docs/components/content.md`
 * D-15): every term of its ontology modules, term search, and one term in detail. Each
 * answer names the model version it was read at; `commit` `null` reads the latest.
 */

export type TermKind = ApiSchema<"OntologyTermKind">;
export type RestrictionAxiom = ApiSchema<"RestrictionAxiom">;
export type RestrictionConstraint = ApiSchema<"RestrictionConstraint">;

export const TERM_KINDS = enumMembers<TermKind>({
  class: true,
  object_property: true,
  datatype_property: true,
  annotation_property: true,
  individual: true,
});
export const RESTRICTION_AXIOMS = enumMembers<RestrictionAxiom>({ subclass_of: true, equivalent_class: true });
export const RESTRICTION_CONSTRAINTS = enumMembers<RestrictionConstraint>({
  some_values_from: true,
  all_values_from: true,
  has_value: true,
  min_cardinality: true,
  max_cardinality: true,
  exact_cardinality: true,
});

export interface TermLabel {
  readonly text: string;
  readonly language: string | null;
}

/** What a term is, in short: enough to list it, place it in a tree and name it. */
export interface TermCard {
  readonly iri: string;
  readonly kind: TermKind;
  readonly labels: readonly TermLabel[];
  readonly definition: string | null;
  /** Named superclasses or superproperties. */
  readonly parents: readonly string[];
  readonly domain: readonly string[];
  readonly range: readonly string[];
  /** `VersionRef` of the first module declaring the term. */
  readonly module: string;
}

export interface OntologyModule {
  /** `VersionRef` `<item id>@<version>`. */
  readonly reference: string;
  readonly itemId: string;
  readonly name: string;
}

export interface OntologyTermListing {
  /** `CollectionVersionRef` of the model version read. */
  readonly version: string;
  readonly modules: readonly OntologyModule[];
  readonly terms: readonly TermCard[];
}

/** One label or definition triple exactly as stored: what an edit replaces. */
export interface TermStatement {
  readonly predicate: string;
  readonly text: string;
  readonly language: string | null;
  /** `null` for plain and language strings. */
  readonly datatype: string | null;
  /** `VersionRef`s of the modules holding the triple. */
  readonly modules: readonly string[];
}

export interface TermRestriction {
  readonly axiom: RestrictionAxiom;
  readonly onProperty: string;
  readonly constraint: RestrictionConstraint;
  /** A class, individual or literal text; `null` for a nested class expression. */
  readonly filler: string | null;
  readonly fillerIsIri: boolean;
  readonly cardinality: number | null;
}

export interface TermUsage {
  readonly kind: ItemKind;
  readonly itemId: string;
  readonly name: string;
  readonly reference: string;
  /** For steps and Workflows: the pinned version that uses the term. */
  readonly via: string | null;
}

export interface TermDetails {
  readonly version: string;
  readonly term: TermCard;
  readonly declaredIn: readonly string[];
  readonly labels: readonly TermStatement[];
  readonly definitions: readonly TermStatement[];
  readonly children: readonly string[];
  readonly restrictions: readonly TermRestriction[];
  /** The term's own triples with the axioms they reach, as Turtle. */
  readonly turtle: string;
  readonly usage: readonly TermUsage[];
}

const ontologyPath = (projectId: string, read: "terms" | "search" | "term" | "checks"): `/${string}` =>
  `/projects/${encodeURIComponent(projectId)}/content/ontology/${read}`;

/** Every term of the model version; with `moduleId`, of that ontology module only. */
export function listOntologyTerms(
  projectId: string,
  commit: string | null,
  moduleId: string | null,
  signal?: AbortSignal,
): Promise<OntologyTermListing> {
  return requestJson({
    method: "GET",
    path: withQuery(ontologyPath(projectId, "terms"), { version: commit, module: moduleId }),
    signal,
    decodeResponse: (body) => {
      const listing = readObject(body, "ontology term listing");
      return {
        version: readString(listing, "version"),
        modules: readArray(listing["modules"], "modules", (item) => {
          const module = readObject(item, "ontology module");
          return {
            reference: readString(module, "reference"),
            itemId: readString(module, "item_id"),
            name: readString(module, "name"),
          };
        }),
        terms: readArray(listing["terms"], "terms", readTermCard),
      };
    },
  });
}

/** Terms whose label or IRI contains `query`, best matches first. */
export function searchOntologyTerms(
  projectId: string,
  commit: string | null,
  query: string,
  signal?: AbortSignal,
): Promise<readonly TermCard[]> {
  return requestJson({
    method: "GET",
    path: withQuery(ontologyPath(projectId, "search"), { query, version: commit }),
    signal,
    decodeResponse: (body) => readArray(readObject(body, "term search result")["terms"], "terms", readTermCard),
  });
}

export function readOntologyTerm(
  projectId: string,
  commit: string | null,
  iri: string,
  signal?: AbortSignal,
): Promise<TermDetails> {
  return requestJson({
    method: "GET",
    path: withQuery(ontologyPath(projectId, "term"), { iri, version: commit }),
    signal,
    decodeResponse: (body) => {
      const details = readObject(body, "term details");
      return {
        version: readString(details, "version"),
        term: readTermCard(details["term"]),
        declaredIn: readStringList(details, "declared_in"),
        labels: readArray(details["labels"], "labels", readStatement),
        definitions: readArray(details["definitions"], "definitions", readStatement),
        children: readStringList(details, "children"),
        restrictions: readArray(details["restrictions"], "restrictions", readRestriction),
        turtle: readString(details, "turtle"),
        usage: readArray(details["usage"], "usage", readUsage),
      };
    },
  });
}

export function readTermCard(value: unknown): TermCard {
  const card = readObject(value, "term card");
  return {
    iri: readString(card, "iri"),
    kind: readOneOf(card, "kind", TERM_KINDS),
    labels: readArray(card["labels"], "labels", (item) => {
      const label = readObject(item, "label");
      return { text: readString(label, "text"), language: readNullableString(label, "language") };
    }),
    definition: readNullableString(card, "definition"),
    parents: readStringList(card, "parents"),
    domain: readStringList(card, "domain"),
    range: readStringList(card, "range"),
    module: readString(card, "module"),
  };
}

function readStatement(value: unknown): TermStatement {
  const statement: JsonObject = readObject(value, "term statement");
  return {
    predicate: readString(statement, "predicate"),
    text: readString(statement, "text"),
    language: readNullableString(statement, "language"),
    datatype: readNullableString(statement, "datatype"),
    modules: readStringList(statement, "modules"),
  };
}

function readRestriction(value: unknown): TermRestriction {
  const restriction = readObject(value, "restriction");
  return {
    axiom: readOneOf(restriction, "axiom", RESTRICTION_AXIOMS),
    onProperty: readString(restriction, "on_property"),
    constraint: readOneOf(restriction, "constraint", RESTRICTION_CONSTRAINTS),
    filler: readNullableString(restriction, "filler"),
    fillerIsIri: readBoolean(restriction, "filler_is_iri"),
    cardinality: readNullableInteger(restriction, "cardinality"),
  };
}

function readUsage(value: unknown): TermUsage {
  const usage = readObject(value, "term usage");
  return {
    kind: readOneOf(usage, "kind", ITEM_KINDS),
    itemId: readString(usage, "item_id"),
    name: readString(usage, "name"),
    reference: readString(usage, "reference"),
    via: readNullableString(usage, "via"),
  };
}

/** The model's checks of one model version (FR-MODEL-4): shapes, competency questions and
 * consistency, as a change set's base is checked. */
export interface ModelVersionChecks {
  /** `<collection id>@<commit>`. */
  readonly version: string;
  readonly status: CheckStatus;
  readonly engine: string;
  readonly results: readonly CheckResult[];
}

/** The checks of the model version; `commit` `null` checks the latest. The server keeps the
 * report of the few most recent versions, so a second look does not run them again. */
export function readModelVersionChecks(projectId: string, commit: string | null, signal?: AbortSignal): Promise<ModelVersionChecks> {
  return requestJson({
    method: "GET",
    path: withQuery(ontologyPath(projectId, "checks"), { version: commit }),
    signal,
    decodeResponse: (body) => {
      const report = readObject(body, "model version checks");
      return {
        version: readString(report, "version"),
        status: readOneOf(report, "status", CHECK_STATUSES),
        engine: readString(report, "engine"),
        results: readCheckResults(report["results"]),
      };
    },
  });
}
