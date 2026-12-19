import { describe, expect, it } from "vitest";
import type { ModelVersionChecks } from "../../../api/content/modelVersionChecksApi";
import type { CannotRunReason, CheckResult, CheckStatus } from "../../../api/content/reviewDecoders";
import { readinessVerdict, stoppedBeforeTheEnd, versionCheckSummary } from "./versionCheckSummary";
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

  // Spec: F30 (orchestrator, 10 Dec): the chip's wording follows the aggregate's priority (`overall_status`: a
  // failure, then a check that could not run, then a pass, then questions alone), and tells a question without an
  // expected answer apart from a passed or failed check.
  it("names the status the aggregate names, in the aggregate's order", () => {
    const all = [result("a", "pass"), result("b", "not_checked"), result("c", "cannot_run"), result("d", "fail")];
    expect(versionCheckSummary(checks(all, [])).key).toBe("fail");
    expect(versionCheckSummary(checks(all.slice(0, 3), [])).key).toBe("notRun");
    expect(versionCheckSummary(checks(all.slice(0, 2), [])).key).toBe("passWithQuestions");
    expect(versionCheckSummary(checks([result("b", "not_checked")], [])).key).toBe("questions");
  });

  it("counts the questions without an expected answer apart from the passing checks", () => {
    expect(
      versionCheckSummary(checks([result("a", "pass"), result("b", "not_checked")], [result("c", "not_checked")])),
    ).toEqual({ tone: "success", key: "passWithQuestions", count: 2 });
    expect(versionCheckSummary(checks([result("b", "not_checked")], [result("c", "not_checked")]))).toEqual({
      tone: "neutral",
      key: "questions",
      count: 2,
    });
  });

  it("says all pass only when every check passed", () => {
    expect(versionCheckSummary(checks([result("a", "pass")], [result("b", "pass")]))).toEqual({
      tone: "success",
      key: "pass",
      count: 0,
    });
  });

  it.each([
    ["en", "Checks: pass · 1 question without expected answer"],
    ["de", "Prüfungen: bestanden · 1 Frage ohne erwartete Antwort"],
  ] as const)("words a question without an expected answer in the page's language (%s)", async (language, expected) => {
    await i18n.changeLanguage(language);
    const summary = versionCheckSummary(checks([result("a", "pass"), result("b", "not_checked")], []));

    expect(i18n.t(`ontologyViewer.checks.chip.${summary.key}`, { count: summary.count })).toBe(expected);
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

describe("running a version's checks again from its panel (checks.md, reuse of a report)", () => {
  const stopped = (reason: CannotRunReason): CheckResult => ({ ...result("s", "cannot_run"), cannotRunReason: reason });

  // Spec: a report whose checks did not finish in time stays on the page until someone runs them again, so the page
  // offers that wherever a check stopped for a reason that may pass when run again, and nowhere else.
  it("is offered where a check of the model or the process graph ran out of time or lost its engine", () => {
    expect(stoppedBeforeTheEnd(checks([stopped("time_limit_exceeded")], []))).toBe(true);
    expect(stoppedBeforeTheEnd(checks([result("a", "pass")], [stopped("engine_failed")]))).toBe(true);
  });

  it("is not offered for checks that ran to their end or that stop the same way every time", () => {
    expect(stoppedBeforeTheEnd(checks([result("a", "fail")], [result("b", "pass")]))).toBe(false);
    expect(stoppedBeforeTheEnd(checks([stopped("invalid_shapes")], []))).toBe(false);
  });
});
