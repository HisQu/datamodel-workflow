import type { TFunction } from "i18next";
import type { Review, ShapeViolation } from "../../../api/content/reviewDecoders";
import { findingFocus, findingFocusName, withItemNames } from "../checks/checkFindings";
import { conflictTermNames } from "../conflicts/conflictTermNames";
import type { DecisionAction } from "./decisionRules";

/** Resolve checks of either graph through the same titles as the checks panel. */
export function inconsistentCheckNames(review: Review): readonly string[] {
  const results = [...(review.checks?.results ?? []), ...(review.checks?.processResults ?? [])];
  return review.mergeBlocks.inconsistencyCheckIds.map((id) => results.find((check) => check.checkId === id)?.title ?? id);
}

/** One report for send-back, passed through the existing decision to the producing step (R-3, F95). */
export function decisionComment(action: DecisionAction, review: Review, prefill: string, t: TFunction, language: string): string {
  if (action !== "request_changes") return "";
  if (!review.mergeBlocks.blocked) return prefill;
  const blocks = review.mergeBlocks;
  const shapes = blocks.shapeViolations;
  const labels = withItemNames(conflictTermNames(review.conflictCheck, language), review.items, [...shapes.introduced, ...shapes.preExisting]);
  const checks = inconsistentCheckNames(review);
  const list = (violations: readonly ShapeViolation[]) => violations.map((violation) =>
    `- ${violation.checkTitle ?? violation.checkId} — ${findingFocusName(findingFocus(violation.finding.focus, labels), t)}: ${violation.finding.message}`,
  ).join("\n");
  return [
    t("reviews.mergeBlocks.explanation"),
    checks.length > 0 ? `${t("reviews.mergeBlocks.inconsistent")}\n${checks.map((name) => `- ${name}`).join("\n")}` : "",
    shapes.introduced.length > 0 ? `${t("reviews.mergeBlocks.introduced")}\n${list(shapes.introduced)}` : "",
    shapes.unlistedIntroduced > 0 ? t("reviews.mergeBlocks.more", { count: shapes.unlistedIntroduced }) : "",
    shapes.preExisting.length > 0 ? `${t("reviews.mergeBlocks.preExisting")}\n${list(shapes.preExisting)}` : "",
    prefill,
  ].filter((part) => part.trim() !== "").join("\n\n");
}
