import type { TFunction } from "i18next";
import type { CheckResult, CheckStatus, FindingSeverity } from "../../../api/content/reviewDecoders";
import type { ChipTone } from "../../../ui/styles/chipStyles";
import { CHECK_STATUS_TONE } from "./checkStatusTone";

/** The severities in the engine's order, most serious first. Only a violation fails a check; the rest are listed. */
const SEVERITIES: readonly FindingSeverity[] = ["violation", "warning", "info"];

export const SEVERITY_TONE: Readonly<Record<FindingSeverity, ChipTone>> = { violation: "danger", warning: "warning", info: "info" };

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

/**
 * For a place that folds the findings away: the status in the review's words, then how many violations, warnings and
 * infos its checks found ("Fail · 1 violation · 1 warning"), and how many more findings were not listed with a severity.
 */
export function rollupText(status: CheckStatus, counts: SeverityCounts, t: TFunction): string {
  const parts = SEVERITIES.filter((severity) => counts.bySeverity[severity] > 0).map((severity) =>
    t(`reviews.checks.severityCounts.${severity}`, { count: counts.bySeverity[severity] }),
  );
  if (counts.unstated > 0) parts.push(t(parts.length > 0 ? "reviews.checks.moreFindings" : "reviews.checks.findings", { count: counts.unstated }));
  return [t(`reviews.checks.status.${status}`), ...parts].join(" · ");
}
