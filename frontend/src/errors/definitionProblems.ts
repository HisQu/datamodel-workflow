import type { TFunction } from "i18next";
import type { DefinitionProblem } from "../api/content/authoring/processAuthoringApi";

/** Field checks with words of their own, `errors.definition.<check>`; a bounded one counts its bound. */
const WORDED_CHECKS: Readonly<Record<string, "plain" | "bounded">> = {
  missing: "plain",
  string_pattern_mismatch: "plain",
  string_too_short: "bounded",
  string_too_long: "bounded",
  too_short: "bounded",
  too_long: "bounded",
};

/** The rules of a single value (`details.rule` of `invalid_value`, as the server's `accounts/domain/values.py`
 * names them), each as the field check that words it. A rule that bundles several, such as `length`, keeps the
 * code's own text. */
const RULE_CHECKS: Readonly<Record<string, string>> = {
  required: "string_too_short",
  minimum_length: "string_too_short",
  maximum_length: "string_too_long",
  format: "string_pattern_mismatch",
  printable: "string_pattern_mismatch",
};

interface FieldWords {
  readonly key: string;
  readonly count?: number;
}

function fieldCheckWords(check: string, limit: unknown): FieldWords | null {
  const worded = WORDED_CHECKS[check];
  if (worded === undefined) return null;
  if (worded === "plain") return { key: `errors.definition.${check}` };
  return typeof limit === "number" ? { key: `errors.definition.${check}`, count: limit } : null;
}

/** What a refused value must be, from the rule it broke and its limit; `null` where they do not say it. */
export function brokenRuleWords(rule: unknown, limit: unknown): FieldWords | null {
  const check = typeof rule === "string" ? RULE_CHECKS[rule] : undefined;
  return check === undefined ? null : fieldCheckWords(check, rule === "required" ? 1 : limit);
}

/**
 * What a definition problem says to a person (NFR-5, TB2-02): a field check in the reader's
 * language, with its bound, and any other field check as not valid; a rule a new author meets
 * by its code, with what it names; any other rule in the sentence module B wrote for it. A
 * validator's English never reaches the screen.
 */
export function definitionProblemText(problem: DefinitionProblem, t: TFunction): string {
  if (problem.rule !== null) return t(`errors.definition.rules.${problem.rule.code}`, problem.rule.values);
  if (problem.check === null) return problem.message;
  const words = fieldCheckWords(problem.check, problem.limit);
  return words === null ? t("errors.definition.invalid") : t(words.key, { count: words.count });
}
