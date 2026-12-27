import type { TFunction } from "i18next";
import type { DataModelReadiness, ModelVersionChecks } from "../../../api/content/modelVersionChecksApi";
import type { CheckResult, CheckStatus } from "../../../api/content/reviewDecoders";
import { statusCounts } from "../../reviews/checks/checkRollup";
import { CHECK_STATUS_TONE } from "../../reviews/checks/checkStatusTone";
import type { ChipTone } from "../../../ui/styles/chipStyles";

/** What stands in the way of a kind's checks, in the server's aggregate order (`overall_status`): how many fail, else
 * that some could not run. The panel lists both. */
type Trouble = "fail" | "notRun";

/** One stretch of the chip's words, a key under `ontologyViewer.checks.chip`. */
interface ChipPart {
  readonly key:
    "notRun" | "pass" | "passWithQuestions" | "questions" | `${"dataModel" | "process" | "alsoProcess"}.${Trouble}`;
  /** How many results back the words: the failures, or the questions without an expected answer. */
  readonly count: number;
}

/** What the version's check chip says (PRV-193): whose checks fail or could not run, the data model's first, the
 * process graph's counted apart. The data model's own status gives the tone, so a process failure beside it is a
 * warning. With no trouble in either, one word for both: that the checks pass, or how many questions have no expected
 * answer. Such a question is never a pass, and never hides one: next to passing checks the chip counts it apart. */
export interface VersionCheckSummary {
  readonly tone: ChipTone;
  readonly parts: readonly ChipPart[];
}

export function versionCheckSummary(checks: ModelVersionChecks): VersionCheckSummary {
  const model = troubleOf(checks.results);
  const process = troubleOf(checks.processResults);
  if (model?.trouble === "notRun" && process?.trouble === "notRun")
    return { tone: CHECK_STATUS_TONE.cannot_run, parts: [{ key: "notRun", count: model.count + process.count }] };
  if (model !== null) {
    const parts: ChipPart[] = [{ key: `dataModel.${model.trouble}`, count: model.count }];
    if (process !== null) parts.push({ key: `alsoProcess.${process.trouble}`, count: process.count });
    return { tone: CHECK_STATUS_TONE[model.trouble === "fail" ? "fail" : "cannot_run"], parts };
  }
  if (process !== null)
    return { tone: "warning", parts: [{ key: `process.${process.trouble}`, count: process.count }] };
  const results = [...checks.results, ...checks.processResults];
  const questions = statusCounts(results).not_checked;
  if (questions === results.length && questions > 0)
    return { tone: CHECK_STATUS_TONE.not_checked, parts: [{ key: "questions", count: questions }] };
  return {
    tone: CHECK_STATUS_TONE.pass,
    parts: [{ key: questions > 0 ? "passWithQuestions" : "pass", count: questions }],
  };
}

function troubleOf(results: readonly CheckResult[]): { readonly trouble: Trouble; readonly count: number } | null {
  const { fail, cannot_run: notRun } = statusCounts(results);
  if (fail > 0) return { trouble: "fail", count: fail };
  return notRun > 0 ? { trouble: "notRun", count: notRun } : null;
}

/** The chip's words in the reader's language. */
export function versionCheckText({ parts }: VersionCheckSummary, t: TFunction): string {
  return parts.map(({ key, count }) => t(`ontologyViewer.checks.chip.${key}`, { count })).join(" · ");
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
