import { type PlacedStatement, type RegestPlacement, wordsOf } from "../regestParts";
import { orderedLabels } from "../../host";
import type { ServedStatement } from "../../servedView";
import { statementCard } from "../../statements/statementCard";
import { type AboxViewProfile, classesAbove, type EntityGroupShape, type Individual, isEvidenceIndividual, nestSaid, type ShownStatement } from "../../statements/statementModel";

/** The focus key of an entity's card and of all its marks, so each mention leads to its one card. */
export const entityKey = (iri: string): string => `entity:${iri}`;
/** The entity a mark's key names; `null` for a statement's. */
export const entityOfKey = (key: string): string | null => (key.startsWith("entity:") ? key.slice("entity:".length) : null);

/**
 * A document's entity groups by its view (Daniel's `render_entities`), from every line shown: as `entityGroups`, but a
 * text's archive reference stands in its head, so no card names it again (usability round 5: "keep each archive
 * reference once"), and a line that describes a text (an individual of the view's text classes, such as a part or
 * the vita) and is no claim names the entities in it, never mentions them.
 */
export function documentEntities({ lines, individuals, placement, profile, parentsOf, entityOf }: {
  readonly lines: readonly ShownStatement<PlacedStatement>[];
  readonly individuals: readonly Individual[];
  readonly placement: RegestPlacement;
  readonly profile: AboxViewProfile;
  readonly parentsOf: (iri: string) => readonly string[];
  /** The entity each mention stands for (`mentionEntities`); absent, none. */
  readonly entityOf?: ReadonlyMap<string, string>;
}): EntityGroup<EntityGroupShape>[] {
  const archive = profile.texts?.archive ?? new Set<string>();
  const archived = new Set(lines.flatMap((line) => [...line.layout.said, ...line.layout.evidence].flatMap((description) => description.rows
    .filter((row) => archive.has(row.property))
    .flatMap((row) => row.values.flatMap((value) => (value.kind === "individual" ? [value.individual.iri] : []))))));
  const above = (classes: readonly string[]) => classesAbove(classes, parentsOf);
  const textClasses = [...(profile.texts?.classes ?? []), ...(profile.texts?.document ?? [])];
  const mentionClasses = profile.mentions;
  const card = profile.statements;
  const isOfAny = (individual: Individual, classes: readonly string[]) => [...individual.classes, ...above(individual.classes)].some((iri) => classes.includes(iri));
  // A claim that also names a part of the text it is stated in (a head's addition) stays a claim: only a line no card
  // reads as a statement can describe a text (conformance diff of 19 Dec).
  const isClaim = (line: ShownStatement<PlacedStatement>) => card !== null && statementCard(nestSaid(line.layout.said)[0], card) !== null;
  const isText = (line: ShownStatement<PlacedStatement>) => !isClaim(line) && [...line.layout.said, ...line.layout.evidence].some(({ individual }) => isOfAny(individual, textClasses));
  return entityGroups({
    lines: lines.filter((line) => !isText(line)),
    individuals: individuals.filter((individual) => !archived.has(individual.iri)),
    isEvidence: (individual) => isEvidenceIndividual(individual, profile, parentsOf),
    classesAbove: above,
    links: profile.entityLinks,
    ...(entityOf === undefined ? {} : { entityOf }),
    ...(profile.wordLinks === undefined ? {} : { wordLinks: profile.wordLinks }),
    partOf: new Map([...placement.parts].flatMap(([key, placed]) => placed.map((statement) => [statement.key, placement.sourcePaths.get(key) ?? key] as const))),
    ...(card?.participation == null ? {} : { involvement: { content: card.content, participation: card.participation.property, parties: new Set([card.participation.actor, card.participation.role]) } }),
    // Words go by link (`entityGroups`) from a line that holds a mention, from an entity's own line, which describes only
    // entities of the view's groups, and, where the view names the links that give words, from a line of evidence alone:
    // its attestation names the one whose words they are, with or without a mention (#256). A claim describes more than
    // entities, so its words stay its own.
    ...(mentionClasses === undefined && profile.wordLinks === undefined ? {} : {
      isMention: (line: ShownStatement<PlacedStatement>) => (line.layout.said.length === 0 ? profile.wordLinks !== undefined
        : line.layout.said.every(({ individual }) => isOfAny(individual, profile.entities.flatMap((group) => group.classes))))
        || [...line.layout.said, ...line.layout.evidence].some(({ individual }) => isOfAny(individual, mentionClasses ?? [])),
    }),
  }, profile.entities);
}

/** A group of entities as the project's view profile names it (C-B7 AB-5): the classes it gathers, in order. */
export interface EntityClasses {
  readonly classes: readonly string[];
}

/** The words of one statement that names an entity and says nothing else, in this text. */
export interface EntityMention {
  /** The statement's key, which its words in the text carry. */
  readonly key: string;
  readonly words: string;
  /** The part of the text it stands in (`regestParts`); `null` for a text without parts. */
  readonly segmentPath: string | null;
  readonly start: number;
}

/** One person, place, benefice or other entity, with what touches it across the document's statements. */
export interface EntityCard {
  readonly individual: Individual;
  /** Its label, else the words it is first named by; `null` for neither. */
  readonly name: string | null;
  /** Its words in this text, in reading order. */
  readonly mentions: readonly EntityMention[];
  /** The lines (`shown.key`) that say something about it, in the order given. */
  readonly statements: readonly string[];
  /** Every span of its mentions in this text, each once: its marks when entity annotation is on. */
  readonly spans: readonly { readonly start: number; readonly end: number }[];
}

/** A profile group with its cards; `shape` is `null` for the entities of no group (Daniel's "Other"). */
export interface EntityGroup<G extends EntityClasses> {
  readonly shape: G | null;
  readonly cards: readonly EntityCard[];
}

export interface EntitySource {
  /** Every line shown, conclusions included, in the order their numbers follow. */
  readonly lines: readonly ShownStatement<PlacedStatement>[];
  /** The individuals the statements describe, as D serves them, in the order they first appear. */
  readonly individuals: readonly Individual[];
  /** Whether an individual belongs to the evidence layer (the profile's evidence classes). */
  readonly isEvidence: (individual: Individual) => boolean;
  /** Every class above one of `classes` by the data model's parents. */
  readonly classesAbove: (classes: readonly string[]) => ReadonlySet<string>;
  /** The properties by which an evidence individual stands for one entity (the profile's `entity_links`). */
  readonly links: ReadonlySet<string>;
  /** Of `links`, those that say whose words a record carries (the profile's `word_links`); absent, all of `links`. */
  readonly wordLinks?: ReadonlySet<string>;
  /** The part each statement sits in, by its key (`regestParts`). */
  readonly partOf: ReadonlyMap<string, string>;
  /**
   * How a statement takes part what it is about (the view's statement card): then a statement touches only the actors
   * and roles of its own content's participations, as Daniel's `involved`, not what those name in turn or what a clause
   * it reads names; absent, everything its triples name.
   */
  readonly involvement?: { readonly content: ReadonlySet<string>; readonly participation: string; readonly parties: ReadonlySet<string> };
  /** Whether a line is a mention, whose words go to its entity; absent, a line that says nothing else is. */
  readonly isMention?: (line: ShownStatement<PlacedStatement>) => boolean;
  /** The entity each mention a claim names stands for (`mentionEntities`): the claim touches that entity. */
  readonly entityOf?: ReadonlyMap<string, string>;
}

/**
 * The entities of a document and what touches each (Daniel's regest viewer, `render_entities`): a
 * card for each individual of a profile group's class, and for each other individual a statement
 * introduces by its class and words alone, as his attested entities are, under "Other". A group
 * takes an individual of one of its classes before one of a class above it; groups keep the
 * profile's order, and its cards follow their IRIs, as Daniel's follow his attestations'. A statement touches an entity when its triples name it, or name what stands for
 * it by one of the profile's entity links (a mention's attestation, a claim's evidence set), as
 * Daniel's paths do; never through the source text the statements are anchored in, which may name
 * other things, such as its archive. A statement that says nothing else gives the entity its words,
 * each passage once; one that says something is listed as a line. No groups, no cards.
 */
export function entityGroups<G extends EntityClasses>(source: EntitySource, groups: readonly G[]): EntityGroup<G>[] {
  if (groups.length === 0) return [];
  // Every statement once, with the line that shows it; one absorbed into a line names only what that line shows.
  const statements = source.lines.flatMap((line) => [
    { placed: line.shown, line: line.shown.key, says: source.isMention === undefined ? line.layout.said.some((description) => description.rows.length > 0) : !source.isMention(line) },
    ...line.absorbed.map((placed) => ({ placed, line: line.shown.key, says: false })),
  ]).map((statement) => ({ ...statement, links: individualRows(statement.placed.statement) }));

  // What a statement that says nothing else is about: the individuals it introduces by their class and words.
  const introduced = new Set(statements.filter((statement) => !statement.says).flatMap((statement) => statement.placed.statement.subjects));
  const groupOf = new Map<string, G | null>();
  for (const individual of source.individuals) {
    if (source.isEvidence(individual) || individual.classes.length === 0) continue;
    const above = source.classesAbove(individual.classes);
    const group = groups.find((shape) => shape.classes.some((iri) => individual.classes.includes(iri)))
      ?? groups.find((shape) => shape.classes.some((iri) => above.has(iri)));
    if (group !== undefined) groupOf.set(individual.iri, group);
    else if (introduced.has(individual.iri)) groupOf.set(individual.iri, null);
  }

  // What stands for which entity, by the profile's links (an attestation for its entity), wherever it is said; and by
  // those of them that say whose words a record carries.
  const linked = (by: ReadonlySet<string>) => {
    const standing = new Map<string, Set<string>>();
    for (const { links } of statements) {
      for (const { subject, predicate, object } of links) {
        if (by.has(predicate)) standing.set(subject, new Set([...(standing.get(subject) ?? []), object]));
      }
    }
    return (named: ReadonlySet<string>) => [...new Set([...named].flatMap((iri) => [...(standing.get(iri) ?? [])]))];
  };
  const standsFor = linked(source.links);
  const wordOwners = source.wordLinks === undefined ? standsFor : linked(source.wordLinks);

  const mentions = new Map<string, EntityMention[]>();
  const spansOf = new Map<string, Map<string, { start: number; end: number }>>();
  const lines = new Map<string, string[]>();
  for (const statement of statements) {
    // The individuals it names: its subjects and the individuals its rows give.
    const named = new Set([...statement.placed.statement.subjects, ...statement.links.map((link) => link.object)]);
    // A declared mention is of the entity it stands for alone, not of what that entity's own description names (a
    // benefice's institution, its place): Daniel's mention -> attestation -> entity. A row's words are one entity's,
    // reached by a link that gives words: where those name several, the data does not say whose they are, and none
    // takes them (#256).
    const owners = wordOwners(named);
    // A claim that names the mentions it hangs on is about the entities they stand for.
    const entityOf = source.entityOf ?? new Map<string, string>();
    const about = statement.says && source.involvement !== undefined ? involved(statement.links, source.involvement, entityOf) : [...named];
    const reached = source.isMention !== undefined && !statement.says ? (owners.length === 1 ? owners : []) : [...about.map((iri) => entityOf.get(iri) ?? iri), ...standsFor(named)];
    const touched = new Set(reached.filter((iri) => groupOf.has(iri)));
    for (const entity of touched) {
      if (statement.says) {
        const listed = lines.get(entity) ?? [];
        if (!listed.includes(statement.line)) lines.set(entity, [...listed, statement.line]);
        continue;
      }
      const spans = wordsOf(statement.placed.statement);
      if (spans.length === 0) continue;
      const marked = spansOf.get(entity) ?? new Map<string, { start: number; end: number }>();
      for (const { start, end } of spans) marked.set(`${String(start)}-${String(end)}`, { start, end });
      spansOf.set(entity, marked);
      // `regestParts` places everything in a text without parts under the path "": no part to name.
      const part = source.partOf.get(statement.placed.key);
      const mention = {
        key: statement.placed.key,
        words: spans.map((span) => span.quote).join(" "),
        segmentPath: part === undefined || part === "" ? null : part,
        start: Math.min(...spans.map((span) => span.start)),
      };
      const known = mentions.get(entity) ?? [];
      if (known.some((other) => other.key === mention.key || (other.start === mention.start && other.words === mention.words))) continue;
      mentions.set(entity, [...known, mention]);
    }
  }

  const cardOf = (individual: Individual): EntityCard => {
    const words = [...(mentions.get(individual.iri) ?? [])].sort((a, b) => a.start - b.start);
    return { individual, name: individual.name ?? words[0]?.words ?? individual.words, mentions: words, statements: lines.get(individual.iri) ?? [], spans: [...(spansOf.get(individual.iri)?.values() ?? [])] };
  };
  const inGroup = (shape: G | null) => source.individuals.filter((individual) => groupOf.has(individual.iri) && groupOf.get(individual.iri) === shape)
    .sort((a, b) => (a.iri < b.iri ? -1 : a.iri > b.iri ? 1 : 0)).map(cardOf);
  return [...groups, null]
    .map((shape) => ({ shape, cards: inGroup(shape) }))
    .filter((group) => group.cards.length > 0);
}

/** A row of a statement that links one individual to another. */
interface IndividualLink {
  readonly subject: string;
  readonly predicate: string;
  readonly object: string;
}

/** A statement's rows whose value is an individual, by the keys D serves. */
function individualRows(statement: ServedStatement): IndividualLink[] {
  return statement.rows.flatMap(({ subject, predicate, value }) => ("individual" in value ? [{ subject, predicate, object: value.individual }] : []));
}

/**
 * The actors and roles of the participations of what a statement's own subject is about, and every other value of it
 * that is a mention (a benefice it concerns), as Daniel's `involved`.
 */
function involved(links: readonly IndividualLink[], { content, participation, parties }: NonNullable<EntitySource["involvement"]>, entityOf: ReadonlyMap<string, string>): string[] {
  const objectsOf = (subjects: ReadonlySet<string>, predicates: ReadonlySet<string>) => new Set(links
    .filter((link) => predicates.has(link.predicate) && subjects.has(link.subject))
    .map((link) => link.object));
  // Its own subject is the one that asserts content and that nothing else in it names (not a premise it rests on).
  const named = new Set(links.map((link) => link.object));
  const subjects = new Set(links.flatMap((link) => (content.has(link.predicate) && !named.has(link.subject) ? [link.subject] : [])));
  const contents = objectsOf(subjects, content);
  const mentioned = links.filter((link) => contents.has(link.subject) && entityOf.has(link.object)).map((link) => link.object);
  return [...objectsOf(objectsOf(contents, new Set([participation])), parties), ...mentioned];
}

/** A group's title as its section and the jump line name it: the view's own title, else its first class named as a kind
 * (`kindOf`); `null` for the entities no group gathers, which the page names itself. */
export function groupTitle(shape: EntityGroupShape | null, language: string, kindOf: (iri: string) => string): string | null {
  if (shape === null) return null;
  const first = shape.classes[0];
  return orderedLabels(shape.title, language)[0]?.value ?? (first === undefined ? "" : kindOf(first));
}
