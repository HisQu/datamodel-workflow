import { describe, expect, it } from "vitest";
import type { ModelVersionChecks } from "../../../api/content/ontologyApi";
import type { CheckResult, CheckStatus } from "../../../api/content/reviewDecoders";
import { readinessVerdict, versionCheckSummary } from "./versionCheckSummary";
import i18n from "../../../i18n";

const result = (checkId: string, status: CheckStatus): CheckResult => ({
  checkId,
  title: null,
  kind: "shapes",
  status,
  summary: "",
  findings: [],
  findingCount: 0,
  ruleSet: null,
  consolidation: null,
  answer: null, cannotRunReason: null, solutionCount: null,
});

const checks = (model: readonly CheckResult[], process: readonly CheckResult[]): ModelVersionChecks => ({
  version: "c@1",
  status: "pass",
  engine: "fictional",
  results: model,
  processStatus: "pass",
  processResults: process,
  failingFocuses: new Set(),
  readiness: { status: "not_checked", summary: "Not exercised.", cases: [] },
});

describe("the version's check chip (design pass section 9)", () => {
  it("counts the failing checks of the model and the process graph alike", () => {
    expect(versionCheckSummary(checks([result("a", "fail"), result("b", "pass")], [result("c", "fail")]))).toEqual({
      tone: "danger",
      key: "fail",
      count: 2,
    });
  });

  it("names the most urgent of all four states: a failure, then a check that could not run, then an unchecked question", () => {
    const all = [result("a", "pass"), result("b", "not_checked"), result("c", "cannot_run"), result("d", "fail")];
    expect(versionCheckSummary(checks(all, [])).key).toBe("fail");
    expect(versionCheckSummary(checks(all.slice(0, 3), [])).key).toBe("notRun");
    expect(versionCheckSummary(checks(all.slice(0, 2), [])).key).toBe("notChecked");
    // does not call a question without a query passed: the chip counts it as not checked, as the list does.
    expect(
      versionCheckSummary(checks([result("a", "pass"), result("b", "not_checked")], [result("c", "not_checked")])),
    ).toEqual({ tone: "neutral", key: "notChecked", count: 2 });
    // says all pass only when every check passed.
    expect(versionCheckSummary(checks([result("a", "pass")], [result("b", "pass")]))).toEqual({
      tone: "success",
      key: "pass",
      count: 2,
    });
  });

  // Spec: #216 (ADR-0045): readiness is a claim about the version for its examples, no merge rule; the chip counts
  // the checks alone, so a version not ready for its examples still reads as its checks say.
  it("leaves the version's readiness for its examples out of the chip", () => {
    const failing = { ...checks([result("a", "pass")], []), readiness: { status: "fail" as const, summary: "A case fails.", cases: [result("r", "fail")] } };

    expect(versionCheckSummary(failing)).toEqual(versionCheckSummary(checks([result("a", "pass")], [])));
  });
});

// Spec: the orchestrator, 19 Nov 18:34: the verdict is the sentence a historian reads first, made of a status and two
// counts the page holds, so the page words it in its own language; the server's sentence stays its hover.
describe("the readiness verdict", () => {
  const readiness = (status: CheckStatus, failing: number) => ({
    status,
    summary: "The server's own sentence.",
    cases: Array.from({ length: 8 }, (_, index) => result(`case-${index}`, index < failing ? status : "pass")),
  });
  const words = (failing: number) => {
    const verdict = readinessVerdict(readiness("fail", failing));
    return i18n.t(`ontologyViewer.checks.readinessVerdict.${verdict.key}`, { count: verdict.count, total: verdict.total });
  };

  it.each([
    ["en", 1, "Not ready: 1 of 8 cases fails."],
    ["en", 2, "Not ready: 2 of 8 cases fail."],
    ["de", 1, "Nicht bereit: 1 von 8 Fällen schlägt fehl."],
    ["de", 2, "Nicht bereit: 2 von 8 Fällen schlagen fehl."],
  ] as const)("says how many cases fail in the page's language (%s, %i)", async (language, failing, expected) => {
    await i18n.changeLanguage(language);

    expect(words(failing)).toBe(expected);
  });

  it("counts every case for a version that is ready", () => {
    expect(readinessVerdict(readiness("pass", 0))).toEqual({ key: "ready", count: 8, total: 8 });
  });
});
