import type { TFunction } from "i18next";
import type { CheckResult } from "../../../api/content/reviewDecoders";
import { checkKindText } from "./checkKinds";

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
 * the row's technical details. `null` where no data words it: a readiness case, a consolidation's row, a question asked
 * over a Run's data, and a stopped check whose reason the report does not name in DMW's terms.
 */
export function wordedCheckSummary(result: CheckResult, t: TFunction): string | null {
  if (!ENGINE_KINDS.has(result.kind) || result.answer !== null || result.consolidation !== null) return null;
  if (result.status === "cannot_run")
    return result.cannotRunReason === null ? null : t(`reviews.checks.cannotRun.${result.cannotRunReason}`);
  // A count means a query ran; not checked, only its expected answer is missing. Without a count (no query, or a
  // report that does not send one) the line names both.
  const counted = result.kind === "competency_question" && result.solutionCount !== null;
  // A reasoning check stored before it named its rules shows no rule set: its pass names OWL 2 RL, as its sentence did.
  const unscoped = REASONING_KINDS.has(result.kind) && result.status === "pass" && result.ruleSet === null;
  const variant = counted ? "Counted" : unscoped ? "WithoutRuleSet" : "";
  const words = t(`reviews.checks.summary.${result.kind}.${result.status}${variant}`, {
    count: result.solutionCount ?? 0,
    defaultValue: "",
  });
  return words === "" ? null : words;
}

/** The same where a check stands alone, such as a link to it: without words of its own, its kind and status. */
export function checkSummaryText(result: CheckResult, t: TFunction): string {
  return (
    wordedCheckSummary(result, t) ?? `${checkKindText(result.kind, t)}: ${t(`reviews.checks.status.${result.status}`)}`
  );
}
