import type { TFunction } from "i18next";
import { READING_UNITS, type UnitCounts } from "../../../api/knowledgeData/readingRoundsApi";

/** How many entities, mentions and claims of a document a reader judged (the orchestrator, 15 Dec: not "x of 45"). */
export function unitProgress(t: TFunction, judged: UnitCounts, units: UnitCounts): string {
  return t("data.readingRounds.judgedUnits", {
    entities: judged.entity ?? 0, entityCount: units.entity ?? 0,
    mentions: judged.mention ?? 0, mentionCount: units.mention ?? 0,
    claims: judged.claim ?? 0, claimCount: units.claim ?? 0,
  });
}

/** Whether every unit of a document with any is judged. */
export const allJudged = (judged: UnitCounts, units: UnitCounts): boolean => READING_UNITS.some((unit) => (units[unit] ?? 0) > 0)
  && READING_UNITS.every((unit) => (judged[unit] ?? 0) >= (units[unit] ?? 0));

/** A unit a reader judges: a statement as a whole, or one mention its entity's statement holds (`part`). */
export interface UnitPlace {
  readonly number: number;
  readonly part: string | null;
}

/** The key a unit's control carries on the page (`data-reading-unit`), and its verdict in the reader's own. */
export const placeOf = (number: number, part: string | null): string => (part === null ? String(number) : `${String(number)} ${part}`);
