import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  readArray,
  readBoolean,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import { readTermLabel, type TermLabel } from "./ontologyApi";

/**
 * A change set's conflict check as the server sends it (`ConflictCheckBody` in
 * `server/src/dmw/api/routes/content/reviews/review_bodies.py`; reviews.md R-5): the findings on
 * connected items and the other modules' dependents, such as accepted results, read with it.
 */

export type ItemKind = ApiSchema<"ProjectItemKind">;
export type ConflictLevel = ApiSchema<"ConflictLevel">;
export type TermChangeKind = ApiSchema<"TermChangeKind">;
export type FindingKind = ApiSchema<"FindingKind">;

export const ITEM_KINDS = enumMembers<ItemKind>({
  few_shot_example: true,
  competency_question: true,
  shapes: true,
  derivation_rule: true,
  label_list: true,
  ontology_module: true,
  prompt: true,
  step: true,
  workflow: true,
  tool: true,
  skill: true,
  artifact: true,
  capability_overrides: true,
});
export const CONFLICT_LEVELS = enumMembers<ConflictLevel>({ conflict: true, check: true, info: true });
const TERM_CHANGE_KINDS = enumMembers<TermChangeKind>({
  removed: true,
  renamed: true,
  added: true,
  signature_changed: true,
  hierarchy_changed: true,
  label_changed: true,
  definition_changed: true,
  other_changed: true,
});
const FINDING_KINDS = enumMembers<FindingKind>({
  term_used: true,
  unused_term_changed: true,
  check_regressed: true,
  possible_duplicate: true,
  derived_source_changed: true,
});

export interface FindingItem {
  readonly kind: ItemKind;
  readonly itemId: string;
  readonly name: string;
  readonly reference: string;
}

/** The item a finding is about, at the head. */
export function readFindingItem(value: unknown): FindingItem {
  const item = readObject(value, "finding item");
  return {
    kind: readOneOf(item, "kind", ITEM_KINDS),
    itemId: readString(item, "item_id"),
    name: readString(item, "name"),
    reference: readString(item, "reference"),
  };
}

export interface ConflictFinding {
  readonly message?: string | null;
  readonly level: ConflictLevel;
  readonly kind: FindingKind;
  readonly item: FindingItem | null;
  readonly term: string | null;
  readonly termChangeKinds: readonly TermChangeKind[];
  readonly renamedTo: string | null;
  readonly via: string | null;
  readonly checkId: string | null;
}

/** Work another module keeps that uses a changed term: an accepted result (#247), read with the review. */
export interface DependentFinding {
  readonly level: ConflictLevel;
  readonly module: string;
  readonly kind: string;
  /** The owning module's key: a result's `<thread>#<entry>`. */
  readonly identifier: string;
  /** The document version it rests on, which names it. */
  readonly document: string;
  readonly term: string;
  readonly termChangeKinds: readonly TermChangeKind[];
  readonly renamedTo: string | null;
}

/** How one term changed, with its labels in every language (the server's `term_changes`). */
export interface TermChange {
  readonly iri: string;
  readonly kinds: readonly TermChangeKind[];
  readonly labels: readonly TermLabel[];
}

export function readTermChange(value: unknown): TermChange {
  const change = readObject(value, "term change");
  return {
    iri: readString(change, "iri"),
    kinds: readArray(change["kinds"], "term change kinds", (kind) => readOneOf({ kind }, "kind", TERM_CHANGE_KINDS)),
    labels: readArray(change["labels"], "labels", readTermLabel),
  };
}

/** An artifact the change leaves out of date that a tool step builds: the offer to keep it up to date in this change set (ADR-0044), or why that step can't. */
export interface MaintainOffer {
  readonly itemId: string;
  readonly role: string;
  readonly step: string;
  readonly problem: string | null;
}

export interface ConflictCheck {
  readonly conflictCheckId: string;
  readonly rulesVersion: string;
  readonly baseChecked: boolean;
  readonly counts: Readonly<Record<ConflictLevel, number>>;
  readonly findings: readonly ConflictFinding[];
  readonly dependents: readonly DependentFinding[];
  readonly maintainOffers: readonly MaintainOffer[];
  /** Labels of changed terms by IRI, each with its language, for plain-language names (`conflictTermNames`). */
  readonly termLabels: Readonly<Record<string, readonly TermLabel[]>>;
}

export function readCounts(object: JsonObject, member: string): Record<ConflictLevel, number> {
  const counts = readObject(object[member], `"${member}"`);
  return {
    conflict: readInteger(counts, "conflict"),
    check: readInteger(counts, "check"),
    info: readInteger(counts, "info"),
  };
}

export function readConflictCheck(value: unknown): ConflictCheck {
  const run = readObject(value, "conflict check");
  const termLabels: Record<string, readonly TermLabel[]> = {};
  for (const change of readArray(run["term_changes"], "term changes", readTermChange)) {
    termLabels[change.iri] = change.labels;
  }
  return {
    conflictCheckId: readString(run, "conflict_check_id"),
    rulesVersion: readString(run, "rules_version"),
    baseChecked: readBoolean(run, "base_checked"),
    counts: readCounts(run, "counts"),
    termLabels,
    findings: readArray(run["findings"], "conflict findings", (item) => {
      const finding = readObject(item, "conflict finding");
      return {
        level: readOneOf(finding, "level", CONFLICT_LEVELS),
        kind: readOneOf(finding, "kind", FINDING_KINDS),
        item: finding["item"] === null ? null : readFindingItem(finding["item"]),
        term: readNullableString(finding, "term"),
        termChangeKinds: readArray(finding["term_change_kinds"], "term change kinds", (kind) =>
          readOneOf({ kind }, "kind", TERM_CHANGE_KINDS),
        ),
        renamedTo: readNullableString(finding, "renamed_to"),
        via: readNullableString(finding, "via"),
        checkId: readNullableString(finding, "check_id"),
        message: finding["message"] === undefined ? null : readNullableString(finding, "message"),
      };
    }),
    // A server from before #247 sends no dependents: none were read with its check.
    dependents:
      run["dependents"] === undefined
        ? []
        : readArray(run["dependents"], "dependents", (item) => {
            const dependent = readObject(item, "dependent");
            return {
              level: readOneOf(dependent, "level", CONFLICT_LEVELS),
              module: readString(dependent, "module"),
              kind: readString(dependent, "kind"),
              identifier: readString(dependent, "identifier"),
              document: readString(dependent, "document"),
              term: readString(dependent, "term"),
              termChangeKinds: readArray(dependent["term_change_kinds"], "term change kinds", (kind) =>
                readOneOf({ kind }, "kind", TERM_CHANGE_KINDS),
              ),
              renamedTo: readNullableString(dependent, "renamed_to"),
            };
          }),
    // A server from before ADR-0044's offer sends none: nothing was offered with its check.
    maintainOffers:
      run["maintain_offers"] === undefined
        ? []
        : readArray(run["maintain_offers"], "maintain offers", (item) => {
            const offer = readObject(item, "maintain offer");
            return {
              itemId: readString(offer, "item_id"),
              role: readString(offer, "role"),
              step: readString(offer, "step"),
              problem: readNullableString(offer, "problem"),
            };
          }),
  };
}
