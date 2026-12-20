import type { DataModelReadiness, ModelVersionChecks } from "../../../api/content/modelVersionChecksApi";
import type { CheckStatus } from "../../../api/content/reviewDecoders";
import { CHECK_STATUS_TONE } from "../../reviews/checks/checkStatusTone";
import type { ChipTone } from "../../../ui/styles/chipStyles";

/** What the version's check chip says, in the server's aggregate order (`overall_status`): how many checks fail,
 * else that some could not run, else that the checks pass, else how many questions have no expected answer.
 * Such a question is never a pass, and never hides one: next to passing checks the chip counts it apart.
 * The model's and the process graph's checks count alike. */
export interface VersionCheckSummary {
  readonly tone: ChipTone;
  readonly key: "fail" | "notRun" | "pass" | "passWithQuestions" | "questions";
  /** How many results back the chip's words: the failures, or the questions without an expected answer. */
  readonly count: number;
}

export function versionCheckSummary(checks: ModelVersionChecks): VersionCheckSummary {
  const results = [...checks.results, ...checks.processResults];
  const counted = (status: CheckStatus) => results.filter((result) => result.status === status).length;
  const failing = counted("fail");
  if (failing > 0) return { tone: CHECK_STATUS_TONE.fail, key: "fail", count: failing };
  if (counted("cannot_run") > 0)
    return { tone: CHECK_STATUS_TONE.cannot_run, key: "notRun", count: counted("cannot_run") };
  const questions = counted("not_checked");
  if (questions === results.length && questions > 0)
    return { tone: CHECK_STATUS_TONE.not_checked, key: "questions", count: questions };
  return { tone: CHECK_STATUS_TONE.pass, key: questions > 0 ? "passWithQuestions" : "pass", count: questions };
}

/** The readiness verdict as the page words it (ADR-0045): its status and two counts the page holds, so it reads in the
 * page's language; the server's sentence stays its hover. */
export interface ReadinessVerdict {
  readonly key: (typeof VERDICT_KEY)[CheckStatus];
  /** The cases with the verdict's status; every case for a version that is ready. */
  readonly count: number;
  readonly total: number;
}

const VERDICT_KEY = {
  fail: "fail",
  cannot_run: "cannotRun",
  not_checked: "notShown",
  pass: "ready",
} as const satisfies Record<CheckStatus, string>;

export function readinessVerdict(readiness: DataModelReadiness): ReadinessVerdict {
  const total = readiness.cases.length;
  const count =
    readiness.status === "pass" ? total : readiness.cases.filter((c) => c.status === readiness.status).length;
  return { key: VERDICT_KEY[readiness.status], count, total };
}
