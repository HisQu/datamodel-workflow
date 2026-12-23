// Spec: checks.md, Status: a check has one of four statuses, each with a meaning of its own, so each is counted alone.
import { expect, it } from "vitest";
import type { CheckResult, CheckStatus } from "../../../api/content/reviewDecoders";
import { statusCounts } from "./checkRollup";

const result = (status: CheckStatus): CheckResult => ({
  checkId: `fictional-${status}`,
  kind: "shapes",
  status,
  title: null,
  summary: "Fictional summary.",
  findings: [],
  findingCount: 0,
  ruleSet: null,
  consolidation: null,
  answer: null,
  cannotRunReason: null,
  solutionCount: null,
});

it.each<[readonly CheckStatus[], Record<CheckStatus, number>]>([
  [[], { pass: 0, fail: 0, cannot_run: 0, not_checked: 0 }],
  [["cannot_run"], { pass: 0, fail: 0, cannot_run: 1, not_checked: 0 }],
  [
    ["not_checked", "pass", "fail", "pass", "cannot_run", "pass", "fail", "not_checked", "not_checked", "not_checked"],
    { pass: 3, fail: 2, cannot_run: 1, not_checked: 4 },
  ],
])("counts each status alone, in any order, and none as 0: %j", (statuses, counts) => {
  expect(statusCounts(statuses.map(result))).toEqual(counts);
});
