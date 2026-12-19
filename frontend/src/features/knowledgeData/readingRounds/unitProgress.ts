import type { TFunction } from "i18next";
import { READING_UNITS, type UnitCounts } from "../../../api/knowledgeData/readingRoundsApi";

/**
 * How many entities, mentions and statements of a document a reader judged (the orchestrator, 15 Dec: not "x of 45"):
 * only the kinds the document has, so no "0 of 0 mentions" stands beside cards that show none to judge.
 */
export function unitProgress(t: TFunction, judged: UnitCounts, units: UnitCounts): string {
  const counted = READING_UNITS.filter((unit) => (units[unit] ?? 0) > 0)
    .map((unit) => t(`data.readingRounds.judgedUnit.${unit}`, { judged: judged[unit] ?? 0, count: units[unit] ?? 0 }));
  return t("data.readingRounds.judgedUnits", { units: counted.join(", ") });
}

/** Whether every unit of a document with any is judged. */
export const allJudged = (judged: UnitCounts, units: UnitCounts): boolean => READING_UNITS.some((unit) => (units[unit] ?? 0) > 0)
  && READING_UNITS.every((unit) => (judged[unit] ?? 0) >= (units[unit] ?? 0));
