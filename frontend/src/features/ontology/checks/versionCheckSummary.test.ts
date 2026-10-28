import { describe, expect, it } from "vitest";
import type { ModelVersionChecks } from "../../../api/content/ontologyApi";
import type { CheckResult, CheckStatus } from "../../../api/content/reviewDecoders";
import { versionCheckSummary } from "./versionCheckSummary";

const result = (checkId: string, status: CheckStatus): CheckResult => ({
  checkId,
  title: null,
  kind: "shapes",
  status,
  summary: "",
  findingMessages: [],
  findingCount: 0,
  ruleSet: null,
});

const checks = (model: readonly CheckResult[], process: readonly CheckResult[]): ModelVersionChecks => ({
  version: "c@1",
  status: "pass",
  engine: "fictional",
  results: model,
  processStatus: "pass",
  processResults: process,
  failingFocuses: new Set(),
});

describe("the version's check chip (design pass section 9)", () => {
  it("counts the failing checks of the model and the process graph alike", () => {
    expect(versionCheckSummary(checks([result("a", "fail"), result("b", "pass")], [result("c", "fail")]))).toEqual({
      tone: "danger",
      key: "fail",
      failing: 2,
    });
  });

  it("says a check could not run only when none fails, and all pass only when every one passed", () => {
    expect(versionCheckSummary(checks([result("a", "pass")], [result("b", "cannot_run")])).key).toBe("notRun");
    expect(versionCheckSummary(checks([result("a", "pass")], [result("b", "pass")])).key).toBe("pass");
  });
});
