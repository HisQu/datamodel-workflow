import type { ModelVersionChecks } from "../../../api/content/ontologyApi";
import type { ChipTone } from "../../../ui/styles/chipStyles";

/** What the version's check chip says: how many checks fail, else whether any could not run,
 * else that all pass. The model's and the process graph's checks count alike. */
export interface VersionCheckSummary {
  readonly tone: ChipTone;
  readonly key: "fail" | "notRun" | "pass";
  readonly failing: number;
}

export function versionCheckSummary(checks: ModelVersionChecks): VersionCheckSummary {
  const results = [...checks.results, ...checks.processResults];
  const failing = results.filter((result) => result.status === "fail").length;
  if (failing > 0) return { tone: "danger", key: "fail", failing };
  if (results.some((result) => result.status === "cannot_run")) return { tone: "warning", key: "notRun", failing };
  return { tone: "success", key: "pass", failing };
}
