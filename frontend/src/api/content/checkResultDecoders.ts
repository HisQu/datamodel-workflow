import { enumMembers, type ApiSchema } from "../apiSchema";
import {
  readArray,
  readInteger,
  readNullableString,
  readObject,
  readOneOf,
  readString,
  type JsonObject,
} from "../http/jsonDecoding";
import { readStringList } from "./contentDecoders";
import { readListedFinding, type ResultFinding } from "./mergeBlockDecoders";

/**
 * A check run's results as the server sends them: in a review, a version's checks, a release's checks and a check
 * step's `check_report` value (`server/src/dmw/kernel/checks.py`), decoded into the web app's types.
 */

export type CheckStatus = ApiSchema<"CheckStatus">;
export const CHECK_STATUSES = enumMembers<CheckStatus>({ pass: true, fail: true, cannot_run: true, not_checked: true });
export type CannotRunReason = ApiSchema<"CannotRunReason">;
export const CANNOT_RUN_REASONS = enumMembers<CannotRunReason>({
  input_too_large: true,
  inference_too_large: true,
  time_limit_exceeded: true,
  result_too_large: true,
  invalid_input: true,
  invalid_shapes: true,
  invalid_query: true,
  invalid_expected_result: true,
  engine_failed: true,
  too_many_checks: true,
  report_too_large: true,
  profile_unavailable: true,
  undecided: true,
});
/** How far the data a question was asked over answers it, asked without its expected answer: the version's questions over a Run's extraction (K-9). */
export type QuestionAnswer = "answered" | "unanswered" | "not_runnable";
const QUESTION_ANSWERS = enumMembers<QuestionAnswer>({ answered: true, unanswered: true, not_runnable: true });

/** What a reasoning check ran, as the engine names it (checks.md): a pass shows no more. */
export interface RuleSet {
  readonly name: string;
  readonly rules: readonly string[];
}

export interface CheckResult {
  readonly checkId: string;
  readonly kind: string;
  readonly status: CheckStatus;
  /** What the check is, in words: a competency question's text, a shapes item's or test data's name (H-01); `null` for the engine's own checks and in results stored before titles. */
  readonly title: string | null;
  /** The server's English sentence, for agents; the screen words the engine's own checks from the typed fields (checkSummary.ts). */
  readonly summary: string;
  /** Why a `cannot_run` check stopped; `null` otherwise and where a body does not carry it. */
  readonly cannotRunReason: CannotRunReason | null;
  /** How many solutions a question's query gave; `null` for other checks and where a body does not carry it. */
  readonly solutionCount: number | null;
  readonly findings: readonly ResultFinding[];
  /** Every finding the check found; `findings` lists at most the engine's limit, a stored report fewer. */
  readonly findingCount: number;
  /** `null` for shapes and questions, and in runs stored before the engine named its rules. */
  readonly ruleSet: RuleSet | null;
  /** A consolidation's relation of a question to the data model's (such as `possible_duplicate`): no query check; `null` for a check that ran. */
  readonly consolidation: string | null;
  /** A question asked over a Run's extraction: whether that data answers it; `null` for any other result, and in reports stored before. */
  readonly answer: QuestionAnswer | null;
}

export interface CheckRun {
  readonly checkRunId: string;
  /** Of the model's and the process graph's checks together. */
  readonly status: CheckStatus;
  readonly results: readonly CheckResult[];
  /** The process graph's checks (process-governance.md PG-3); `null` if none ran. */
  readonly processResults: readonly CheckResult[] | null;
  /** Module B's answer: the run left the process graph's checks out, so `status` covers only the rest. */
  readonly processGraphNotChecked?: boolean;
}

/** A check run, as the review serves it and as a check step's `check_report` value holds it. */
export function readCheckRun(value: unknown): CheckRun {
  const run = readObject(value, "check run");
  const { status, results, processResults, processGraphNotChecked = false } = readCheckReport(run);
  return { checkRunId: readString(run, "check_run_id"), status, results, processResults, processGraphNotChecked };
}

/** A `check_report` value as a step reads it: a check run's, or a tool's that names no run, such as a consolidation's. */
export interface CheckReport {
  readonly status: CheckStatus;
  /** The report's own summary, where it gives one. */
  readonly summary: string | null;
  readonly results: readonly CheckResult[];
  readonly processResults: readonly CheckResult[] | null;
  /** As `CheckRun`'s; a step's value names none. */
  readonly processGraphNotChecked?: boolean;
}

export function readCheckReport(value: unknown): CheckReport {
  const report = readObject(value, "check report");
  return {
    status: readOneOf(report, "status", CHECK_STATUSES),
    summary: report["summary"] === undefined ? null : readNullableString(report, "summary"),
    results: readCheckResults(report["results"]),
    processResults: readProcessResults(report),
    processGraphNotChecked: report["process_graph_not_checked"] === true,
  };
}

/** The review serves `process: {results}` (or null); a `check_report` value holds
 * `process_results` only when the process graph was checked. */
function readProcessResults(run: JsonObject): readonly CheckResult[] | null {
  const section = run["process"];
  if (section !== undefined && section !== null) {
    return readCheckResults(readObject(section, "process checks")["results"]);
  }
  return run["process_results"] === undefined ? null : readCheckResults(run["process_results"]);
}

export function readCheckResults(value: unknown): readonly CheckResult[] {
  return readArray(value, "check results", (item) => {
    const result = readObject(item, "check result");
    return {
      checkId: readString(result, "check_id"),
      kind: readString(result, "kind"),
      status: readOneOf(result, "status", CHECK_STATUSES),
      title: result["title"] === undefined ? null : readNullableString(result, "title"),
      summary: readString(result, "summary"),
      // Hints for wording, not part of every report: a tool's own check report may name its own reasons, and then the
      // row shows the report's sentence as written instead of failing to read (Sol r1).
      cannotRunReason: CANNOT_RUN_REASONS.find((reason) => reason === result["cannot_run_reason"]) ?? null,
      solutionCount: Number.isInteger(result["solution_count"]) ? (result["solution_count"] as number) : null,
      findings: readArray(result["findings"], "findings", readListedFinding),
      findingCount: readInteger(result, "finding_count"),
      ruleSet: readRuleSet(result["rule_set"]),
      consolidation: result["consolidation"] === undefined ? null : readNullableString(result, "consolidation"),
      answer: result["answer"] === undefined ? null : readOneOf(result, "answer", QUESTION_ANSWERS),
    };
  });
}

function readRuleSet(value: unknown): RuleSet | null {
  if (value === undefined || value === null) return null;
  const ruleSet = readObject(value, "rule set");
  return { name: readString(ruleSet, "name"), rules: readStringList(ruleSet, "rules") };
}
