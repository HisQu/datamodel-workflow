import { isJsonObject, type JsonObject, type TermLabel } from "../host";
import type { ServedStatement } from "../servedView";
import { amountReadingOf, dateReadingOf, textFactsOf, titlesOf, type AmountReadingShape, type DateReadingShape, type TextFactsShape } from "./valueReadings";

/** An individual the statements describe, as D serves it (`dmw-regest-view/2` `individuals`). */
export interface Individual {
  /** Its served key: an IRI, or a blank node's key within its result. */
  readonly iri: string;
  /** The label the data gives it, in the reader's language, without the view's bookkeeping notes; `null` without. */
  readonly name: string | null;
  /** The words of the first statement that types it, which a page may name it by without a label. */
  readonly words: string | null;
  /** The IRIs of the classes it is typed with. */
  readonly classes: readonly string[];
}

/**
 * A value a statement gives a property: an individual the data describes, a model term, or text. An individual read
 * through a mention (`mentionEntities`) is the entity, with the mention the statement names in `mention`.
 */
export type StatementValue =
  | { readonly kind: "individual"; readonly individual: Individual; readonly mention?: Individual }
  | { readonly kind: "term"; readonly iri: string }
  | { readonly kind: "text"; readonly text: string };

/** What one statement says about one individual: its properties, each with its values. */
export interface StatementDescription {
  readonly individual: Individual;
  readonly rows: readonly { readonly property: string; readonly values: readonly StatementValue[] }[];
}

/**
 * What a statement says, individual by individual, as Daniel's regest viewer shows it (F94), from its served rows: D
 * has already left out its classes and names, told individuals from terms and chosen one language. A value the
 * statements' individuals don't describe is an individual the data only names. A value that is a mention of an entity
 * (`entityOf`, by the view's `mentionPath`) reads as that entity, as Daniel's viewer reads a claim's slots where the
 * data model has a claim name the mention, not the entity; a mention's own rows stay as written.
 */
export function describeStatement(statement: ServedStatement, individuals: ReadonlyMap<string, Individual>, entityOf: ReadonlyMap<string, string> = NO_MENTIONS): StatementDescription[] {
  const descriptions = new Map(statement.subjects.map((subject) => [subject, new Map<string, StatementValue[]>()] as const));
  const individualOf = (key: string): Individual => individuals.get(key) ?? { iri: key, name: null, words: null, classes: [] };
  for (const { subject, predicate, value } of statement.rows) {
    const rows = descriptions.get(subject) ?? new Map<string, StatementValue[]>();
    descriptions.set(subject, rows);
    const entity = "individual" in value && !entityOf.has(subject) ? entityOf.get(value.individual) : undefined;
    const shown: StatementValue = "literal" in value ? { kind: "text", text: value.literal }
      : "term" in value ? { kind: "term", iri: value.term }
      : entity === undefined ? { kind: "individual", individual: individualOf(value.individual) }
      : { kind: "individual", individual: individualOf(entity), mention: individualOf(value.individual) };
    rows.set(predicate, [...(rows.get(predicate) ?? []), shown]);
  }
  return [...descriptions].flatMap(([key, rows]) => {
    const individual = individuals.get(key);
    return individual === undefined ? [] : [{ individual, rows: [...rows].map(([property, values]) => ({ property, values })) }];
  });
}

const NO_MENTIONS: ReadonlyMap<string, string> = new Map();

/**
 * The entity each mention stands for, by its key: the end of the view's `mentionPath` from it (Daniel's mention →
 * attestation → entity), over the rows of every statement given, which may say each step in a statement of its own.
 * A mention whose path ends nowhere, or at more than one individual, stands for none, so data of an older shape, whose
 * claims name the entity itself, reads as written. A mention given to another entity is read at its last successor by
 * the view's `successor` property, as Daniel's `current` reads it (a cycle ends the walk).
 */
export function mentionEntities(statements: readonly ServedStatement[], path: readonly string[], successor?: string): Map<string, string> {
  const links = linksBy(statements.flatMap((statement) => statement.rows.flatMap(({ subject, predicate, value }) => ("individual" in value ? [{ subject, property: predicate, object: value.individual }] : []))), successor === undefined ? path : [...path, successor]);
  const one = (property: string, from: string): string | undefined => {
    const next = links.get(property)?.get(from);
    return next?.size === 1 ? [...next][0] : undefined;
  };
  const current = (mention: string): string => {
    const seen = new Set<string>();
    let at = mention;
    for (let next: string | undefined = mention; next !== undefined && !seen.has(next); next = successor === undefined ? undefined : one(successor, next)) {
      seen.add(next);
      at = next;
    }
    return at;
  };
  const entities = new Map<string, string>();
  for (const mention of new Set([...(links.get(path[0] ?? "")?.keys() ?? []), ...(links.get(successor ?? "")?.keys() ?? [])])) {
    const [entity, ...others] = pathEnds(links, current(mention), path, false);
    if (entity !== undefined && others.length === 0) entities.set(mention, entity);
  }
  return entities;
}

/** What each individual names by each of `properties`, from links an individual makes to another; other links are left out. */
export type LinksByProperty = ReadonlyMap<string, ReadonlyMap<string, ReadonlySet<string>>>;

export function linksBy(links: Iterable<{ readonly subject: string; readonly property: string; readonly object: string }>, properties: readonly string[]): LinksByProperty {
  const by = new Map(properties.map((property) => [property, new Map<string, Set<string>>()] as const));
  for (const { subject, property, object } of links) {
    const named = by.get(property);
    if (named !== undefined) named.set(subject, new Set([...(named.get(subject) ?? []), object]));
  }
  return by;
}

/**
 * The individuals `from` reaches by `path`, property by property (the view's one path follower: a mention's to its
 * entity, a text's to what carries its date and archive); `from` itself by an empty path, none where the path breaks
 * off, and every one where it branches, unless `branching` is false: then a step that names more than one leads nowhere
 * (#256: where the data does not say whose a record is, none takes it).
 */
export function pathEnds(links: LinksByProperty, from: string, path: readonly string[], branching = true): Set<string> {
  let reached = new Set([from]);
  for (const property of path) {
    reached = new Set([...reached].flatMap((at) => {
      const next = [...(links.get(property)?.get(at) ?? [])];
      return branching || next.length === 1 ? next : [];
    }));
  }
  return reached;
}

/**
 * How a project lays out its instance data (C-B7 AB-5), from the `dmw-abox-view/1` artifact it
 * binds to `abox_view`: the classes and properties of the evidence layer, which anchors a
 * statement in its text rather than saying what the text says.
 */
export interface AboxViewProfile {
  readonly evidenceClasses: ReadonlySet<string>;
  readonly evidenceProperties: ReadonlySet<string>;
  /** How one statement reads (Daniel's statement card); `null` shows what it says as written. */
  readonly statements: StatementCardShape | null;
  /** The groups of the cards of persons, places and the like after the texts, in order; `[]` for none. */
  readonly entities: readonly EntityGroupShape[];
  /** The properties by which an evidence individual stands for one entity (a mention's way to its entity); empty for none. */
  readonly entityLinks: ReadonlySet<string>;
  /** Statements concluded from others: a row of `premises` names what another statement says; `null` for none. */
  readonly conclusions: { readonly premises: string } | null;
  /** What heads each text: its date and archive reference (`valueReadings`); `null` for none. */
  readonly texts: TextFactsShape | null;
  /** How a date reads as one date; `null` shows dates as written. */
  readonly dates: DateReadingShape | null;
  /** How an amount reads as one amount; `null` shows amounts as written. */
  readonly amounts: AmountReadingShape | null;
  /** The classes of a mention, whose record gives its words to the entity it stands for; absent: a record that says nothing else does. */
  readonly mentions?: readonly string[];
  /** The properties from a mention a claim names to the entity it stands for, in order (`mentionEntities`); absent: a claim's values read as written. */
  readonly mentionPath?: readonly string[];
  /** The property by which a mention given to another entity names its successor, read in its place; absent: none followed. */
  readonly mentionSuccessor?: string;
  /** Of `entityLinks`, those that say whose words a record carries (an attestation's entity), not those that only tie
   * evidence to a claim; absent: a record of evidence alone gives no words. */
  readonly wordLinks?: ReadonlySet<string>;
  /** Words marking a name's closing parenthesis as bookkeeping, left out of the name shown. */
  readonly nameNotes?: readonly string[];
  /** The name of the entities' mark layer, its switch's label, by language; absent: DMW's own word. */
  readonly entityLayer?: readonly TermLabel[];
  /** The colours of statement kinds by family, the first that fits counting; `[]`: DMW's own per kind. */
  readonly families?: readonly FamilyShape[];
}

/** Statements about an individual of `classes`, or of a class under one, and their marks, in `colour` (`#rrggbb`). */
export interface FamilyShape {
  readonly classes: readonly string[];
  readonly colour: string;
}

/** One group of entity cards (Daniel's viewer): the individuals of `classes`, or of a class under one, under `title`. */
export interface EntityGroupShape {
  readonly classes: readonly string[];
  readonly title: readonly TermLabel[];
  /** Its mentions' marks; `null`: DMW's own. */
  readonly colour?: string | null;
}

/**
 * Daniel's statement card, as data: `content` names the properties by which a statement says what
 * it is about, an event or a state, whose class is its kind; `participation` reads who takes part
 * in that as one line, "actor as role".
 */
export interface StatementCardShape {
  readonly content: ReadonlySet<string>;
  readonly participation: ParticipationShape | null;
  /** The rows that show at the Essentials level beside its participants and links; `null`: every row. */
  readonly essentials?: ReadonlySet<string> | null;
  /** The property by which what it is about names a clause a passage reads as a whole; `null` for none. */
  readonly clause?: string | null;
  /** Its review status, where the data gives one (`statementStatus`); absent: none shown on the card. */
  readonly status?: StatusShape;
}

/** The property that gives a statement its status, and the statuses its card leaves unmarked (Daniel's: the candidate). */
export interface StatusShape {
  readonly property: string;
  readonly unmarked: ReadonlySet<string>;
}

/** Who takes part, in which role; `roleWords` words a role the data gives as an individual (interim, below). */
export interface ParticipationShape {
  readonly property: string;
  readonly actor: string;
  readonly role: string;
  readonly roleWords?: readonly RoleWordShape[];
}

/**
 * Built provisionally, removed once the project's data model labels its role terms (Johannes, 4 Nov 16:37-16:39): the
 * words for a role given as an individual, such as a benefice, in an event of class `event`: "as <words> <its name>".
 */
export interface RoleWordShape {
  readonly event: string;
  readonly roleClass: string;
  readonly words: readonly TermLabel[];
}

/** A project without a profile: nothing is evidence, every row shows (AB-5's neutral fallback). */
export const NO_VIEW_PROFILE: AboxViewProfile = { evidenceClasses: new Set(), evidenceProperties: new Set(), statements: null, entities: [], entityLinks: new Set(), conclusions: null, texts: null, dates: null, amounts: null };

/** A `#rrggbb` colour as the view gives it; anything else is none. */
const colourOf = (value: unknown): string | null => (typeof value === "string" && /^#[0-9a-f]{6}$/i.test(value) ? value : null);

/** A view profile from the definition of the artifact a project binds to `abox_view`; `null` for anything that is no document view. */
export function viewProfileOf(definition: JsonObject | null): AboxViewProfile | null {
  const content = definition?.["schema"] === "dmw-abox-view/1" ? definition["content"] : null;
  const evidence = isJsonObject(content) ? content["evidence"] : null;
  if (!isJsonObject(content) || !isJsonObject(evidence)) return null;
  const iris = (value: unknown) => new Set(Array.isArray(value) ? value.filter((iri): iri is string => typeof iri === "string") : []);
  const card = content["statements"];
  const participation = isJsonObject(card) ? card["participation"] : null;
  const { property, actor, role } = isJsonObject(participation) ? participation : {};
  const roleWords = isJsonObject(participation) ? roleWordsOf(participation["role_words"]) : [];
  const status = isJsonObject(card) ? card["status"] : null;
  const groups = content["entities"];
  const conclusions = content["conclusions"];
  const premises = isJsonObject(conclusions) ? conclusions["premises"] : null;
  return {
    evidenceClasses: iris(evidence["classes"]),
    evidenceProperties: iris(evidence["properties"]),
    statements: isJsonObject(card) ? {
      content: iris(card["content"]),
      participation: typeof property === "string" && typeof actor === "string" && typeof role === "string" ? { property, actor, role, roleWords } : null,
      ...(Array.isArray(card["essentials"]) ? { essentials: iris(card["essentials"]) } : {}),
      ...(typeof card["clause"] === "string" ? { clause: card["clause"] } : {}),
      ...(isJsonObject(status) && typeof status["property"] === "string" ? { status: { property: status["property"], unmarked: iris(status["unmarked"]) } } : {}),
    } : null,
    entities: Array.isArray(groups) ? groups.filter(isJsonObject).map((group) => ({
      classes: [...iris(group["classes"])],
      title: titlesOf(group["title"]),
      ...(colourOf(group["colour"]) === null ? {} : { colour: colourOf(group["colour"]) }),
    })) : [],
    // Fields added after the first release are read only where an item gives them (document-view.md DV-3).
    ...(Array.isArray(content["mentions"]) ? { mentions: [...iris(content["mentions"])] } : {}),
    ...(Array.isArray(content["mention_path"]) ? { mentionPath: content["mention_path"].filter((iri): iri is string => typeof iri === "string") } : {}),
    ...(typeof content["mention_successor"] === "string" ? { mentionSuccessor: content["mention_successor"] } : {}),
    ...(Array.isArray(content["word_links"]) ? { wordLinks: iris(content["word_links"]) } : {}),
    ...(Array.isArray(content["entity_layer"]) ? { entityLayer: titlesOf(content["entity_layer"]) } : {}),
    ...(Array.isArray(content["name_notes"]) ? { nameNotes: content["name_notes"].filter((note): note is string => typeof note === "string" && note !== "") } : {}),
    ...(Array.isArray(content["families"]) ? { families: content["families"].filter(isJsonObject).flatMap((family) => {
      const colour = colourOf(family["colour"]);
      return colour === null ? [] : [{ classes: [...iris(family["classes"])], colour }];
    }) } : {}),
    entityLinks: iris(content["entity_links"]),
    conclusions: typeof premises === "string" ? { premises } : null,
    texts: textFactsOf(content["texts"]),
    dates: dateReadingOf(content["dates"]),
    amounts: amountReadingOf(content["amounts"]),
  };
}

/** The profile's interim role words (`participation.role_words.words`); none where it has none or they don't fit. */
function roleWordsOf(value: unknown): RoleWordShape[] {
  const words = isJsonObject(value) ? value["words"] : null;
  if (!Array.isArray(words)) return [];
  return words.filter(isJsonObject).flatMap((word) => {
    const { event, role_class: roleClass, words: texts } = word;
    if (typeof event !== "string" || typeof roleClass !== "string" || !Array.isArray(texts)) return [];
    const labels = texts.filter(isJsonObject).flatMap(({ language, text }) => (typeof language === "string" && typeof text === "string" ? [{ language, text }] : []));
    return labels.length === 0 ? [] : [{ event, roleClass, words: labels }];
  });
}

/** A statement's descriptions as the view lays them out: what it says, then its evidence, folded. */
export interface StatementLayout {
  readonly said: readonly StatementDescription[];
  readonly evidence: readonly StatementDescription[];
}

/**
 * The one rule that sets a statement's evidence apart (Demo 2's accept step, 4 Nov): an individual
 * of an evidence class, or of a class under one by the data model's parents, is evidence with all
 * its rows. Any other keeps its rows, but for those of an evidence property or whose every value is
 * evidence, which go with the evidence under its name. The data stays as written; only where it
 * shows changes.
 */
/** Whether an individual is of an evidence class, or of a class under one by the data model's parents (AB-5). */
export function isEvidenceIndividual(individual: Individual, profile: AboxViewProfile, parentsOf: (iri: string) => readonly string[]): boolean {
  return [...individual.classes, ...classesAbove(individual.classes, parentsOf)].some((iri) => profile.evidenceClasses.has(iri));
}

export function layOutStatement(descriptions: readonly StatementDescription[], profile: AboxViewProfile, parentsOf: (iri: string) => readonly string[]): StatementLayout {
  const isEvidence = (individual: Individual) => isEvidenceIndividual(individual, profile, parentsOf);
  const isEvidenceRow = (row: StatementDescription["rows"][number]) => profile.evidenceProperties.has(row.property)
    || (row.values.length > 0 && row.values.every((value) => value.kind === "individual" && isEvidence(value.individual)));
  const said: StatementDescription[] = [];
  const evidence: StatementDescription[] = [];
  for (const description of descriptions) {
    if (isEvidence(description.individual)) {
      evidence.push(description);
      continue;
    }
    const links = description.rows.filter(isEvidenceRow);
    said.push(links.length === 0 ? description : { ...description, rows: description.rows.filter((row) => !links.includes(row)) });
    if (links.length > 0) evidence.push({ individual: description.individual, rows: links });
  }
  return { said, evidence };
}

/** A statement to show on its own, how it is laid out, and the statements it shows for: those that only name an individual it gives as a value. */
export interface ShownStatement<T> {
  readonly shown: T;
  readonly layout: StatementLayout;
  readonly absorbed: readonly T[];
}

/**
 * Statements shown together, without repeating one (O-1): a statement that only types and names
 * individuals another of them shows as values (a Place "Sonstwo" that a Petition's "benefice in"
 * names) is shown by that value, with its class, and not again on its own, unless it has a note.
 * Only a value shown open counts, not one under the other's evidence: `layOut`, the statement's
 * `layOutStatement`, is the one answer both read (Sol review R1, 4 Nov). The first statement that
 * names it takes it; order is kept.
 */
export function absorbNamedIndividuals<T extends { readonly statement: Pick<ServedStatement, "note"> }>(items: readonly T[], layOut: (item: T) => StatementLayout): ShownStatement<T>[] {
  const laidOut = items.map((item) => ({ item, layout: layOut(item) }));
  const namedOnly = ({ said, evidence }: StatementLayout) => said.length + evidence.length > 0 && [...said, ...evidence].every((description) => description.rows.length === 0);
  const valuesShown = ({ said }: StatementLayout) => new Set(said.flatMap((description) => description.rows.flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : [])))));
  const absorber = new Map<T, T>();
  for (const { item, layout } of laidOut) {
    // One with a note keeps its own line, where the note shows.
    if (!namedOnly(layout) || item.statement.note !== "") continue;
    const named = [...layout.said, ...layout.evidence].map((description) => description.individual.iri);
    const by = laidOut.find((other) => other.item !== item && !namedOnly(other.layout) && named.every((iri) => valuesShown(other.layout).has(iri)));
    if (by !== undefined) absorber.set(item, by.item);
  }
  return laidOut
    .filter(({ item }) => !absorber.has(item))
    .map(({ item, layout }) => ({ shown: item, layout, absorbed: items.filter((other) => absorber.get(other) === item) }));
}

/**
 * A line without the rows `isDropped` names, and without what only those rows reach (a conclusion's premises, a clause
 * its card names elsewhere): another card shows it, so nothing shows twice. Everything else it says stays.
 */
export function withoutRows<T>(line: ShownStatement<T>, isDropped: (row: StatementDescription["rows"][number]) => boolean): ShownStatement<T> {
  const individualsIn = (rows: StatementDescription["rows"]) => rows.flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : [])));
  const dropped = new Set(individualsIn(line.layout.said.flatMap((description) => description.rows.filter(isDropped))));
  // What a dropped description names goes with it, unless a description kept names it too.
  for (let grown = true; grown;) {
    grown = false;
    const stillNamed = new Set(line.layout.said.filter((description) => !dropped.has(description.individual.iri)).flatMap((description) => individualsIn(description.rows.filter((row) => !isDropped(row)))));
    for (const description of line.layout.said.filter((each) => dropped.has(each.individual.iri))) {
      for (const iri of individualsIn(description.rows)) if (!dropped.has(iri) && !stillNamed.has(iri)) { dropped.add(iri); grown = true; }
    }
  }
  const said = line.layout.said.filter((description) => !dropped.has(description.individual.iri)).map((description) => ({ ...description, rows: description.rows.filter((row) => !isDropped(row)) }));
  return { ...line, layout: { ...line.layout, said } };
}

/** A description with what the same statement says about its values drawn under them. */
export interface NestedDescription {
  readonly individual: Individual;
  readonly rows: readonly { readonly property: string; readonly values: readonly (StatementValue | NestedValue)[] }[];
}

/** A value described in the same statement, under it; `mention` as a `StatementValue`'s. */
export interface NestedValue {
  readonly kind: "nested";
  readonly description: NestedDescription;
  readonly mention?: Individual;
}

/**
 * What a statement says, read as one whole (usability round 1, 4 Nov): each description that a
 * value of another names (a claim's event, the event's participations) sits under that value,
 * once; the rest are its roots, in order. Nothing is dropped: a description no root reaches,
 * as in a cycle, is a root of its own.
 */
export function nestSaid(said: readonly StatementDescription[]): NestedDescription[] {
  const byIri = new Map(said.map((description) => [description.individual.iri, description]));
  const named = new Set(said.flatMap((description) => description.rows.flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" && value.individual.iri !== description.individual.iri ? [value.individual.iri] : [])))));
  const placed = new Set<string>();
  const nest = (description: StatementDescription): NestedDescription => {
    placed.add(description.individual.iri);
    return {
      individual: description.individual,
      rows: description.rows.map((row) => ({
        property: row.property,
        values: row.values.map((value) => {
          const inner = value.kind === "individual" ? byIri.get(value.individual.iri) : undefined;
          if (inner === undefined || placed.has(inner.individual.iri)) return value;
          return value.kind === "individual" && value.mention !== undefined ? { kind: "nested" as const, description: nest(inner), mention: value.mention } : { kind: "nested" as const, description: nest(inner) };
        }),
      })),
    };
  };
  const nested = said.filter((description) => !named.has(description.individual.iri)).map(nest);
  for (const description of said) if (!placed.has(description.individual.iri)) nested.push(nest(description));
  return nested;
}

/** A part's lines as they are read: those that say something first, in text order, then those that are only evidence (AB-5). */
export function saidFirst<T>(items: readonly ShownStatement<T>[]): ShownStatement<T>[] {
  return [...items.filter((item) => item.layout.said.length > 0), ...items.filter((item) => item.layout.said.length === 0)];
}

/** Its classes without those above another of them (`Petition`, not also `Event`), by the data model's parents. */
export function mostSpecificClasses(classes: readonly string[], parentsOf: (iri: string) => readonly string[]): string[] {
  const general = classesAbove(classes, parentsOf);
  return classes.filter((iri) => !general.has(iri));
}

/** Every class above one of `classes` by the data model's parents. */
export function classesAbove(classes: readonly string[], parentsOf: (iri: string) => readonly string[]): Set<string> {
  const above = new Set<string>();
  const todo = classes.flatMap(parentsOf);
  for (let next = todo.pop(); next !== undefined; next = todo.pop()) {
    if (above.has(next)) continue;
    above.add(next);
    todo.push(...parentsOf(next));
  }
  return above;
}
