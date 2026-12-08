import type { TFunction } from "i18next";
import type { CheckResult } from "../../../api/content/reviewDecoders";

/** The kinds the check engine runs itself (server kernel/checks.py `CheckKind`): their summary follows from the result's data. */
const ENGINE_KINDS: ReadonlySet<string> = new Set(["consistency", "unsatisfiable_classes", "shapes", "test_data", "competency_question", "run"]);

/**
 * A check's summary in the reader's language, worded from what the result states as data: its kind, status, why it
 * stopped and how many results a question gave. The server's `summary` is an English sentence for agents; it shows as
 * served only where no data words it: a readiness case, a consolidation's row and a question asked over a Run's data
 * compose theirs from names, and a stopped check whose reason a body does not carry.
 */
export function checkSummaryText(result: CheckResult, t: TFunction): string {
  if (!ENGINE_KINDS.has(result.kind) || result.answer !== null || result.consolidation !== null) return result.summary;
  if (result.status === "cannot_run") {
    return result.cannotRunReason === null ? result.summary : t(`reviews.checks.cannotRun.${result.cannotRunReason}`);
  }
  if (result.kind === "competency_question") {
    // A query's results are counted; an ASK compared with its expected answer, or no query yet, has none.
    const counted = result.solutionCount === null ? {} : { count: result.solutionCount };
    return t(`reviews.checks.summary.competency_question.${result.status}${result.solutionCount === null ? "" : "Counted"}`, { ...counted, defaultValue: result.summary });
  }
  return t(`reviews.checks.summary.${result.kind}.${result.status}`, { defaultValue: result.summary });
}
