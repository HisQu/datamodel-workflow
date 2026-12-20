import type { TFunction } from "i18next";
import { READING_UNITS, type UnitCounts } from "../../../api/knowledgeData/readingRoundsApi";

/**
 * How many entities, mentions and statements of a document a reader judged (the orchestrator, 15 Dec: not "x of 45"):
 * only the kinds the document has, so no "0 of 0 mentions" stands beside cards that show none to judge; `null` for a
 * document with nothing to judge, such as an erased result.
 */
export function unitProgress(t: TFunction, judged: UnitCounts, units: UnitCounts): string | null {
  const counted = READING_UNITS.filter((unit) => (units[unit] ?? 0) > 0).map((unit) =>
    t(`data.readingRounds.judgedUnit.${unit}`, { judged: judged[unit] ?? 0, count: units[unit] ?? 0 }),
  );
  return counted.length === 0 ? null : t("data.readingRounds.judgedUnits", { units: counted.join(", ") });
}

/** Whether every unit of a document with any is judged. */
export const allJudged = (judged: UnitCounts, units: UnitCounts): boolean =>
  READING_UNITS.some((unit) => (units[unit] ?? 0) > 0) &&
  READING_UNITS.every((unit) => (judged[unit] ?? 0) >= (units[unit] ?? 0));

/** A unit a reader judges: a statement as a whole, or one mention its entity's statement holds (`part`). */
export interface UnitPlace {
  readonly number: number;
  readonly part: string | null;
}

/** The key a unit's control carries on the page (`data-reading-unit`), and its verdict in the reader's own. */
export const placeOf = (number: number, part: string | null): string =>
  part === null ? String(number) : `${String(number)} ${part}`;
