import { enumMembers, type ApiSchema } from "../apiSchema";
import { jsonBody, requestJson, withQuery } from "../http/httpClient";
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
import {
  ITEM_KINDS,
  readChangeSetSummary,
  readLicencePermission,
  type ChangeSetSummary,
  type ItemKind,
  type LicencePermission,
} from "./reviewDecoders";

/**
 * The project ontology at one model version (FR-MODEL-1, `docs/components/content.md`
 * D-15): every term of its ontology modules, term search, and one term in detail. Each
 * answer names the model version it was read at; `commit` `null` reads the latest.
 */

export type TermKind = ApiSchema<"OntologyTermKind">;
export type RestrictionAxiom = ApiSchema<"ClassAxiom">;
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
  /** Its definition in every language its modules give; the viewer picks its own language first (F29). */
  readonly definitions: readonly TermLabel[];
  /** Named superclasses or superproperties. */
  readonly parents: readonly string[];
  readonly domain: readonly string[];
  readonly range: readonly string[];
  /** `VersionRef` of the first module declaring the term. */
  readonly module: string;
  /** `owl:deprecated true` in some module: retired, kept for what still uses it. */
  readonly deprecated: boolean;
  /** The terms that replace a retired one. */
  readonly replacedBy: readonly string[];
}

/** What a module extends: the domain model, or the DMW process ontology (a release of it, or
 * an extension). */
export type OntologyModuleGraph = ApiSchema<"CheckedGraph">;

const MODULE_GRAPHS = enumMembers<OntologyModuleGraph>({ model: true, process: true });

export interface OntologyModule {
  /** `VersionRef` `<item id>@<version>`. */
  readonly reference: string;
  readonly itemId: string;
  readonly name: string;
  readonly graph: OntologyModuleGraph;
  /** Whether it is the version's DMW process ontology, which its process checks read: its
   * library is the project's DMW basis. */
  readonly core: boolean;
  /** The pinned library it comes from, such as the DMW basis; `null` for the project's own. */
  readonly library: { readonly projectId: string; readonly version: string } | null;
  /** The release its own file names (`owl:versionInfo`), such as `0.8.1`; `null` for none. */
  readonly release: string | null;
  /** The upstream file the project pins it to (checks.md TA-2); `null` for a module the project writes. */
  readonly upstream: UpstreamPin | null;
  /** The ontologies it imports (`owl:imports`) that no module of the version holds, by IRI:
   * DMW fetches no import, so their terms and axioms are not in the data model. */
  readonly missingImports: readonly string[];
  /** What its one `owl:Ontology` says of itself (F29); `null` where it declares none or several. */
  readonly header: OntologyHeader | null;
}

/** A module's ontology header: its names, licence and imports, in every language it gives. */
export interface OntologyHeader {
  readonly iri: string;
  readonly versionIri: string | null;
  readonly titles: readonly TermLabel[];
  readonly descriptions: readonly TermLabel[];
  readonly imports: readonly string[];
  readonly licence: string | null;
}

/** Where a pinned module comes from: one file of a repository at one commit. */
export interface UpstreamPin {
  readonly repository: string;
  readonly commit: string;
  readonly path: string;
  readonly licence: string | null;
  /** Whether the item was changed in DMW since its import from the file. */
  readonly modified: boolean;
  /** Whether a publication may carry it changed: its licence allows derivatives, or its owners gave permission. */
  readonly shareable: boolean;
  readonly permission: LicencePermission | null;
  /** A link to the original file at the pinned commit; `null` for a host whose file pages DMW doesn't know. */
  readonly fileLink: string | null;
}

/** A repository the version's modules are pinned to, however the pins write it, and the branch
 * or tag a check for its newer versions reads; `null` for none. Module B groups them. */
export interface UpstreamRepository {
  readonly repository: string;
  readonly ref: string | null;
}

/** What a person's line names, as module B reads it for the import. */
export interface UpstreamVersion {
  readonly repository: string;
  readonly ref: string;
  /** B's rule (`is_commit`): a full commit ID, or a branch or tag the pins then follow. */
  readonly refKind: "commit" | "branch_or_tag";
}

const REF_KINDS = enumMembers<UpstreamVersion["refKind"]>({ commit: true, branch_or_tag: true });

/** A namespace the model's modules declare (their `@prefix`), a namespace with no term yet too. */
export interface DeclaredNamespace {
  readonly prefix: string;
  readonly namespace: string;
}

export interface OntologyTermListing {
  /** `CollectionVersionRef` of the model version read. */
  readonly version: string;
  readonly modules: readonly OntologyModule[];
  readonly terms: readonly TermCard[];
  /** By prefix; none from a server that doesn't serve them. */
  readonly namespaces: readonly DeclaredNamespace[];
  /** None from a server that doesn't serve them. */
  readonly upstreamRepositories: readonly UpstreamRepository[];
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

export const ontologyPath = (
  projectId: string,
  read: "terms" | "search" | "term" | "checks" | "upstream-version",
): `/${string}` => `/projects/${encodeURIComponent(projectId)}/content/ontology/${read}`;

/** Every term of the modules the model version sees, its own and its pinned libraries' (the
 * closure's whole view, D-08); with `moduleIds`, of those modules only. */
export function listOntologyTerms(
  projectId: string,
  commit: string | null,
  moduleIds: readonly string[] | null,
  signal?: AbortSignal,
): Promise<OntologyTermListing> {
  return requestJson({
    method: "GET",
    path: withQuery(ontologyPath(projectId, "terms"), { version: commit, module: moduleIds }),
    signal,
    decodeResponse: readOntologyTermListing,
  });
}

/** The terms listing as module B serves it; `namespaces` is optional (b89), absent meaning none. */
/** One graph's own terms at the exact item version read, read without a project (#287's data-model viewer). */
export interface ItemTerms {
  readonly reference: string;
  readonly terms: readonly TermCard[];
  readonly namespaces: readonly DeclaredNamespace[];
}

export function readItemTerms(body: unknown): ItemTerms {
  const read = readObject(body, "item terms");
  return {
    reference: readString(read, "reference"),
    terms: readArray(read["terms"], "terms", readTermCard),
    namespaces: readArray(read["namespaces"], "namespaces", readDeclaredNamespace),
  };
}

function readDeclaredNamespace(item: unknown): DeclaredNamespace {
  const declared = readObject(item, "declared namespace");
  return { prefix: readString(declared, "prefix"), namespace: readString(declared, "namespace") };
}

export function readOntologyTermListing(body: unknown): OntologyTermListing {
  const listing = readObject(body, "ontology term listing");
  const namespaces = listing["namespaces"];
  const repositories = listing["upstream_repositories"];
  return {
    version: readString(listing, "version"),
    modules: readArray(listing["modules"], "modules", (item) => {
      const module = readObject(item, "ontology module");
      const library = module["library"];
      return {
        reference: readString(module, "reference"),
        itemId: readString(module, "item_id"),
        name: readString(module, "name"),
        graph: readOneOf(module, "graph", MODULE_GRAPHS),
        core: readBoolean(module, "core"),
        library:
          library === null || library === undefined
            ? null
            : (() => {
                const pinned = readObject(library, "module library");
                return { projectId: readString(pinned, "project_id"), version: readString(pinned, "version") };
              })(),
        release: readNullableString(module, "release"),
        upstream: module["upstream"] == null ? null : readUpstreamPin(module["upstream"]),
        missingImports: module["missing_imports"] === undefined ? [] : readStringList(module, "missing_imports"),
        header: module["header"] == null ? null : readOntologyHeader(module["header"]),
      };
    }),
    terms: readArray(listing["terms"], "terms", readTermCard),
    namespaces: namespaces === undefined ? [] : readArray(namespaces, "namespaces", readDeclaredNamespace),
    upstreamRepositories:
      repositories === undefined ? [] : readArray(repositories, "upstream repositories", readUpstreamRepository),
  };
}

function readUpstreamRepository(value: unknown): UpstreamRepository {
  const pinned = readObject(value, "upstream repository");
  return { repository: readString(pinned, "repository"), ref: readNullableString(pinned, "ref") };
}

/**
 * The repository and the branch, tag or commit the line `named` names, as the import of the pinned modules reads it
 * at the model version `commit` (module B's one reader): any usual address or link, completed from the pins. The line
 * goes in the body: a pasted address may hold a credential, which a request line would carry into access logs.
 */
export function readUpstreamVersion(
  projectId: string,
  commit: string,
  named: string,
  signal?: AbortSignal,
): Promise<UpstreamVersion> {
  return requestJson({
    method: "POST",
    path: withQuery(ontologyPath(projectId, "upstream-version"), { version: commit }),
    body: jsonBody({ named } satisfies ApiSchema<"UpstreamVersionLineBody">),
    signal,
    decodeResponse: (body) => {
      const read = readObject(body, "upstream version");
      return {
        repository: readString(read, "repository"),
        ref: readString(read, "ref"),
        refKind: readOneOf(read, "ref_kind", REF_KINDS),
      };
    },
  });
}

/** The project's imports of a newer upstream version that wait for review or revision, newest first (module B's keys). */
export function listWaitingImports(projectId: string, signal?: AbortSignal): Promise<readonly ChangeSetSummary[]> {
  return requestJson({
    method: "GET",
    path: `/projects/${encodeURIComponent(projectId)}/content/upstream-imports`,
    signal,
    decodeResponse: (body) => readArray(body, "waiting imports", readChangeSetSummary),
  });
}

function readUpstreamPin(value: unknown): UpstreamPin {
  const pin = readObject(value, "upstream pin");
  return {
    repository: readString(pin, "repository"),
    commit: readString(pin, "commit"),
    path: readString(pin, "path"),
    licence: readNullableString(pin, "licence"),
    modified: readBoolean(pin, "modified"),
    shareable: readBoolean(pin, "shareable"),
    permission: readLicencePermission(pin["permission"]),
    fileLink: pin["file_link"] === undefined ? null : readNullableString(pin, "file_link"),
  };
}

/**
 * The upstream file the item `itemId` was imported from, as the project's pins name it at the model version `commit`
 * (the latest when `null`); `null` for an item no pin names. DMW stores the item canonically (content.md D-9).
 */
/** The pin that names an item, with the release its file names for itself (`owl:versionInfo`), as the module list reads it. */
export type UpstreamFile = UpstreamPin & { readonly release: string | null };

export function readUpstreamFile(
  projectId: string,
  itemId: string,
  commit: string | null,
  signal?: AbortSignal,
): Promise<UpstreamFile | null> {
  return requestJson({
    method: "GET",
    path: withQuery(`/projects/${encodeURIComponent(projectId)}/content/upstream-file`, {
      item: itemId,
      version: commit,
    }),
    signal,
    decodeResponse: (body) =>
      body === null
        ? null
        : { ...readUpstreamPin(body), release: readNullableString(readObject(body, "upstream file"), "release") },
  });
}

export type MatchedField = ApiSchema<"MatchedField">;
const MATCHED_FIELDS = enumMembers<MatchedField>({
  iri: true,
  label: true,
  alternative_label: true,
  trigger_form: true,
  local_name: true,
  definition: true,
});

/** A term the search found, and why: the field and form that matched. */
export interface TermSearchHit {
  readonly term: TermCard;
  readonly matched: { readonly field: MatchedField; readonly text: string; readonly language: string | null };
}

/** Terms matching `query` by IRI, CURIE, label, alternative label, abbreviation, local name
 * or definition, best matches first. */
export function searchOntologyTerms(
  projectId: string,
  commit: string | null,
  query: string,
  signal?: AbortSignal,
): Promise<readonly TermSearchHit[]> {
  return requestJson({
    method: "GET",
    path: withQuery(ontologyPath(projectId, "search"), { query, version: commit }),
    signal,
    decodeResponse: (body) => readArray(readObject(body, "term search result")["hits"], "hits", readSearchHit),
  });
}

function readSearchHit(value: unknown): TermSearchHit {
  const hit = readObject(value, "term search hit");
  const matched = readObject(hit["matched"], "matched");
  return {
    term: readTermCard(hit["term"]),
    matched: {
      field: readOneOf(matched, "field", MATCHED_FIELDS),
      text: readString(matched, "text"),
      language: readNullableString(matched, "language"),
    },
  };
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

/** A label with its language tag, `null` without one. */
export function readTermLabel(value: unknown): TermLabel {
  const label = readObject(value, "label");
  return { text: readString(label, "text"), language: readNullableString(label, "language") };
}

function readOntologyHeader(value: unknown): OntologyHeader {
  const header = readObject(value, "ontology header");
  return {
    iri: readString(header, "iri"),
    versionIri: readNullableString(header, "version_iri"),
    titles: readArray(header["titles"], "titles", readTermLabel),
    descriptions: readArray(header["descriptions"], "descriptions", readTermLabel),
    imports: readStringList(header, "imports"),
    licence: readNullableString(header, "licence"),
  };
}

export function readTermCard(value: unknown): TermCard {
  const card = readObject(value, "term card");
  return {
    iri: readString(card, "iri"),
    kind: readOneOf(card, "kind", TERM_KINDS),
    labels: readArray(card["labels"], "labels", readTermLabel),
    definitions: readArray(card["definitions"], "definitions", readTermLabel),
    parents: readStringList(card, "parents"),
    domain: readStringList(card, "domain"),
    range: readStringList(card, "range"),
    module: readString(card, "module"),
    deprecated: card["deprecated"] === undefined ? false : readBoolean(card, "deprecated"),
    replacedBy: card["replaced_by"] === undefined ? [] : readStringList(card, "replaced_by"),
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
