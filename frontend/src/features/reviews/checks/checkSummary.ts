import type { TFunction } from "i18next";
import type { CheckResult } from "../../../api/content/reviewDecoders";

/** The kinds the check engine runs itself (server kernel/checks.py `CheckKind`): their summary follows from the result's data. */
const ENGINE_KINDS: ReadonlySet<string> = new Set([
  "consistency",
  "unsatisfiable_classes",
  "shapes",
  "test_data",
  "competency_question",
  "run",
]);

/** The reasoning checks, whose pass is only as wide as the rules they ran (AUD-12). */
const REASONING_KINDS: ReadonlySet<string> = new Set(["consistency", "unsatisfiable_classes"]);

/**
 * A check's summary in the reader's language, worded from what the result states as data: its kind, status, why it
 * stopped and how many results a question gave. It claims no more than those fields hold; the server's `summary`, an
 * English sentence that may say more (what stopped a check, warnings left to the data model), shows beside it under
 * the row's technical details. It shows as served where no data words it: a readiness case, a consolidation's row, a
 * question asked over a Run's data, and a stopped check whose reason the report does not name in DMW's terms.
 */
export function checkSummaryText(result: CheckResult, t: TFunction): string {
  if (!ENGINE_KINDS.has(result.kind) || result.answer !== null || result.consolidation !== null) return result.summary;
  if (result.status === "cannot_run") {
    return result.cannotRunReason === null ? result.summary : t(`reviews.checks.cannotRun.${result.cannotRunReason}`);
  }
  if (result.kind === "competency_question" && result.solutionCount !== null) {
    // A count means a query ran; not checked, only its expected answer is missing. Without a count (no query, or a
    // report that does not send one) the line names both.
    return result.status === "not_checked"
      ? t("reviews.checks.summary.competency_question.not_checkedCounted")
      : t(`reviews.checks.summary.competency_question.${result.status}Counted`, {
          count: result.solutionCount,
          defaultValue: result.summary,
        });
  }
  // A reasoning check stored before it named its rules shows no rule set: its pass names OWL 2 RL, as its sentence did.
  const unscoped =
    REASONING_KINDS.has(result.kind) && result.status === "pass" && result.ruleSet === null ? "WithoutRuleSet" : "";
  return t(`reviews.checks.summary.${result.kind}.${result.status}${unscoped}`, { defaultValue: result.summary });
}
