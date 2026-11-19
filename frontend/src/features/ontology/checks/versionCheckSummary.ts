import type { DataModelReadiness, ModelVersionChecks } from "../../../api/content/ontologyApi";
import type { CheckStatus } from "../../../api/content/reviewDecoders";
import { CHECK_STATUS_TONE } from "../../reviews/checks/checkStatusTone";
import type { ChipTone } from "../../../ui/styles/chipStyles";

/** What the version's check chip says: how many checks fail, else whether any could not run,
 * else how many questions are not checked, else that all pass. The model's and the process
 * graph's checks count alike. */
export interface VersionCheckSummary {
  readonly tone: ChipTone;
  readonly key: (typeof CHIP_KEY)[CheckStatus];
  /** How many results have the status the chip names. */
  readonly count: number;
}

/** The chip's wording of each status, the most urgent first. */
const CHIP_KEY = {
  fail: "fail",
  cannot_run: "notRun",
  not_checked: "notChecked",
  pass: "pass",
} as const satisfies Record<CheckStatus, string>;

export function versionCheckSummary(checks: ModelVersionChecks): VersionCheckSummary {
  const results = [...checks.results, ...checks.processResults];
  for (const status of Object.keys(CHIP_KEY) as CheckStatus[]) {
    const count = results.filter((result) => result.status === status).length;
    if (count > 0) return { tone: CHECK_STATUS_TONE[status], key: CHIP_KEY[status], count };
  }
  return { tone: CHECK_STATUS_TONE.pass, key: CHIP_KEY.pass, count: 0 };
}

/** The readiness verdict as the page words it (ADR-0045): its status and two counts the page holds, so it reads in the
 * page's language; the server's sentence stays its hover. */
export interface ReadinessVerdict {
  readonly key: (typeof VERDICT_KEY)[CheckStatus];
  /** The cases with the verdict's status; every case for a version that is ready. */
  readonly count: number;
  readonly total: number;
}

const VERDICT_KEY = { fail: "fail", cannot_run: "cannotRun", not_checked: "notShown", pass: "ready" } as const satisfies Record<CheckStatus, string>;

export function readinessVerdict(readiness: DataModelReadiness): ReadinessVerdict {
  const total = readiness.cases.length;
  const count = readiness.status === "pass" ? total : readiness.cases.filter((c) => c.status === readiness.status).length;
  return { key: VERDICT_KEY[readiness.status], count, total };
}
