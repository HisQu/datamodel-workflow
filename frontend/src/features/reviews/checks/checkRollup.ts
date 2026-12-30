import type { TFunction } from "i18next";
import type { CheckResult, CheckStatus, FindingSeverity } from "../../../api/content/reviewDecoders";
import type { ChipTone } from "../../../ui/styles/chipStyles";
import { CHECK_STATUS_TONE } from "./checkStatusTone";

/** The severities in the engine's order, most serious first. Only a violation fails a check; the rest are listed. */
const SEVERITIES: readonly FindingSeverity[] = ["violation", "warning", "info"];

export const SEVERITY_TONE: Readonly<Record<FindingSeverity, ChipTone>> = {
  violation: "danger",
  warning: "warning",
  info: "info",
};

/** How many results have each status (checks.md, Status): the one count every place that says so reads. */
export function statusCounts(results: readonly CheckResult[]): Readonly<Record<CheckStatus, number>> {
  const counts: Record<CheckStatus, number> = { pass: 0, fail: 0, cannot_run: 0, not_checked: 0 };
  for (const { status } of results) counts[status] += 1;
  return counts;
}

/** The one process result of a run that left the process graph out (the server's `PROCESS_GRAPH_NOT_CHECKED`). */
export function isProcessGraphNotChecked(result: CheckResult): boolean {
  return result.checkId === "process:run" && result.kind === "run" && result.status === "not_checked";
}

/** How many listed findings carry each severity, and how many findings have none stated: unlisted ones, a readiness case's. */
export interface SeverityCounts {
  readonly bySeverity: Readonly<Record<FindingSeverity, number>>;
  readonly unstated: number;
}

export function severityCounts(results: readonly CheckResult[]): SeverityCounts {
  const bySeverity: Record<FindingSeverity, number> = { violation: 0, warning: 0, info: 0 };
  let unstated = 0;
  for (const result of results) {
    let stated = 0;
    for (const { severity } of result.findings) {
      if (severity === null) continue;
      bySeverity[severity] += 1;
      stated += 1;
    }
    unstated += Math.max(result.findingCount - stated, 0);
  }
  return { bySeverity, unstated };
}

/** The status's tone, except that a pass with warnings, or with info only, says so (#236); a failure stays a failure. */
export function statusTone(status: CheckStatus, counts: SeverityCounts): ChipTone {
  if (status !== "pass") return CHECK_STATUS_TONE[status];
  if (counts.bySeverity.warning > 0) return SEVERITY_TONE.warning;
  return counts.bySeverity.info > 0 ? SEVERITY_TONE.info : CHECK_STATUS_TONE.pass;
}

/** How many listed findings carry each severity, most serious first ("1 violation", "2 warnings"); none for none. */
export function severityParts(counts: SeverityCounts, t: TFunction): string[] {
  return SEVERITIES.filter((severity) => counts.bySeverity[severity] > 0).map((severity) =>
    t(`reviews.checks.severityCounts.${severity}`, { count: counts.bySeverity[severity] }),
  );
}

/**
 * A check's status in the review's words, then what it found by severity ("Pass · 2 warnings", #236), so a pass
 * with warnings or info says which in words, not by its tone alone.
 */
export function statusText(status: CheckStatus, counts: SeverityCounts, t: TFunction): string {
  return [t(`reviews.checks.status.${status}`), ...severityParts(counts, t)].join(" · ");
}

/**
 * For a place that folds the findings away: the listed findings by severity, then how many more the engine did not
 * list, so a capped list never reads as the whole ("100 violations · 2 more findings").
 */
export function findingParts(counts: SeverityCounts, t: TFunction): string[] {
  const parts = severityParts(counts, t);
  if (counts.unstated === 0) return parts;
  return [
    ...parts,
    t(parts.length > 0 ? "reviews.checks.moreFindings" : "reviews.checks.findings", { count: counts.unstated }),
  ];
}

/** The status with all its findings, as `findingParts` counts them ("Fail · 1 violation · 1 warning"). */
export function rollupText(status: CheckStatus, counts: SeverityCounts, t: TFunction): string {
  return [t(`reviews.checks.status.${status}`), ...findingParts(counts, t)].join(" · ");
}
