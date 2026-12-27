import { describe, expect, it } from "vitest";
import type { ModelVersionChecks } from "../../../api/content/modelVersionChecksApi";
import type { CheckResult, CheckStatus } from "../../../api/content/reviewDecoders";
import { readinessVerdict, versionCheckSummary, versionCheckText } from "./versionCheckSummary";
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
  answer: null,
  cannotRunReason: null,
  solutionCount: null,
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
  mayRunAgain: false,
});

// Spec: PRV-193 (C-B31): the chip says whose checks fail, the data model's or the process graph's, and the data model's
// own status gives its tone. F30 (orchestrator, 10 Dec): a failure comes before a check that could not run, then a
// pass, then questions alone, and a question without an expected answer is neither passed nor failed.
describe("the version's check chip", () => {
  const pass = result("a", "pass");
  const fail = result("b", "fail");
  const stopped = result("c", "cannot_run");
  const question = result("d", "not_checked");

  it.each([
    [
      "only a process check fails",
      [pass],
      [fail, pass],
      "warning",
      "Process checks: 1 fails",
      "Prozessprüfungen: 1 schlägt fehl",
    ],
    [
      "only data model checks fail",
      [fail, fail],
      [pass],
      "danger",
      "Data model checks: 2 fail",
      "Datenmodell-Prüfungen: 2 schlagen fehl",
    ],
    [
      "both fail",
      [fail],
      [fail, fail],
      "danger",
      "Data model checks: 1 fails · process: 2 fail",
      "Datenmodell-Prüfungen: 1 schlägt fehl · Prozess: 2 schlagen fehl",
    ],
    [
      "the data model's fail before one that could not run",
      [stopped, fail],
      [],
      "danger",
      "Data model checks: 1 fails",
      "Datenmodell-Prüfungen: 1 schlägt fehl",
    ],
    [
      "the data model's could not run, a process check fails",
      [stopped],
      [fail],
      "warning",
      "Data model checks: not run · process: 1 fails",
      "Datenmodell-Prüfungen: nicht gelaufen · Prozess: 1 schlägt fehl",
    ],
    [
      "only a process check could not run",
      [pass],
      [stopped],
      "warning",
      "Process checks: not run",
      "Prozessprüfungen: nicht gelaufen",
    ],
    ["neither could run", [stopped], [stopped], "warning", "Checks: not run", "Prüfungen: nicht gelaufen"],
    ["all pass", [pass], [pass], "success", "Checks: all pass", "Prüfungen: alle bestanden"],
    [
      "a question beside passing checks",
      [pass, question],
      [],
      "success",
      "Checks: pass · 1 question without expected answer",
      "Prüfungen: bestanden · 1 Frage ohne erwartete Antwort",
    ],
    [
      "questions alone",
      [question],
      [question],
      "neutral",
      "Checks: 2 questions without expected answer",
      "Prüfungen: 2 Fragen ohne erwartete Antwort",
    ],
  ] as const)("says it in both languages where %s", async (_case, model, process, tone, english, german) => {
    const summary = versionCheckSummary(checks(model, process));

    expect(summary.tone).toBe(tone);
    await i18n.changeLanguage("en");
    expect(versionCheckText(summary, i18n.t)).toBe(english);
    await i18n.changeLanguage("de");
    expect(versionCheckText(summary, i18n.t)).toBe(german);
  });

  // Spec: #216 (ADR-0045): readiness is a claim about the version for its examples, no merge rule; the chip counts
  // the checks alone, so a version not ready for its examples still reads as its checks say.
  it("leaves the version's readiness for its examples out of the chip", () => {
    const failing = {
      ...checks([result("a", "pass")], []),
      readiness: { status: "fail" as const, summary: "A case fails.", cases: [result("r", "fail")] },
    };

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
    return i18n.t(`ontologyViewer.checks.readinessVerdict.${verdict.key}`, {
      count: verdict.count,
      total: verdict.total,
    });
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
