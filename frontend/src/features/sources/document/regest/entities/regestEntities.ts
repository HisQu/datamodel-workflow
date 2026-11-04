import type { Individual, ShownStatement } from "../../../../knowledgeData/abox/aboxViewModel";
import type { PlacedStatement } from "../regestParts";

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
}

/** A profile group with its cards; `shape` is `null` for the entities of no group (Daniel's "Other"). */
export interface EntityGroup<G extends EntityClasses> {
  readonly shape: G | null;
  readonly cards: readonly EntityCard[];
}

export interface EntitySource {
  /** `<document>@<version>`: only spans in this text are its words. */
  readonly document: string;
  /** Every line shown, conclusions included, in the order their numbers follow. */
  readonly lines: readonly ShownStatement<PlacedStatement>[];
  /** The individuals the statements describe (`groupIndividuals`), in the order they first appear. */
  readonly individuals: readonly Individual[];
  /** Whether an individual belongs to the evidence layer (the profile's evidence classes). */
  readonly isEvidence: (individual: Individual) => boolean;
  /** Every class above one of `classes` by the data model's parents. */
  readonly classesAbove: (classes: readonly string[]) => ReadonlySet<string>;
  /** The part each statement sits in, by its key (`regestParts`). */
  readonly partOf: ReadonlyMap<string, string>;
}

/** Red first: no cards yet. */
export function entityGroups<G extends EntityClasses>(_source: EntitySource, _groups: readonly G[]): EntityGroup<G>[] {
  return [];
}
