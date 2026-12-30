// Spec: #236. Shapes findings carry SHACL's severity (violation, warning, info) and only a violation fails a check
// (`server/src/dmw/data/checks/shapes.py`). Each listed finding names its severity; a passing check with warnings looks
// amber and one with info only looks informational; a failure keeps its failure look. Where the findings fold away
// (the Run's step line), the one chip counts them by severity.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import type { CheckReport, CheckResult, ResultFinding } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { reviewLead } from "../focus/leadFacts";
import ChecksPanel from "../page/ChecksPanel";
import { fictionalReview } from "../state/reviewFixtures";
import CheckReportChip from "./CheckReportChip";
import CheckResultList from "./CheckResultList";

const shapes = (
  status: CheckResult["status"],
  findings: readonly ResultFinding[],
  findingCount = findings.length,
): CheckResult => ({
  checkId: "fictional-shapes@1",
  kind: "shapes",
  status,
  title: "Fictional benefice shapes",
  summary: "Fictional summary.",
  findings,
  findingCount,
  ruleSet: null,
  consolidation: null,
  answer: null,
  cannotRunReason: null,
  solutionCount: null,
});

const LEFT_OUT: CheckResult = { ...shapes("not_checked", []), checkId: "process:run", kind: "run" };

const visibleText = (markup: string) => markup.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
const list = (results: readonly CheckResult[]) => renderToStaticMarkup(createElement(CheckResultList, { results }));
const rollup = (report: CheckReport) => renderToStaticMarkup(createElement(CheckReportChip, { report }));
/** The check's own chip: the first chip of its row. */
const statusChip = (markup: string) => /<span class="app-chip[^"]*"[^>]*>[^<]*<\/span>/u.exec(markup)?.[0] ?? "";

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("check findings by severity (#236)", () => {
  it.each(["en", "de"])(
    "names each finding's severity in a mixed failure, and keeps the failure look (%s)",
    async (language) => {
      await i18n.changeLanguage(language);
      const markup = list([
        shapes("fail", [
          { message: "A fictional benefice names no diocese.", severity: "violation" },
          { message: "A fictional benefice has no label in German.", severity: "warning" },
        ]),
      ]);
      const text = visibleText(markup);

      expect(statusChip(markup)).toContain("app-chip-danger");
      expect(statusChip(markup)).toContain(i18n.t("reviews.checks.status.fail"));
      expect(text).toContain(`${i18n.t("reviews.checks.severity.violation")} A fictional benefice names no diocese.`);
      expect(text).toContain(
        `${i18n.t("reviews.checks.severity.warning")} A fictional benefice has no label in German.`,
      );
    },
  );

  it("shows a pass with only info in the info look where the findings fold away", () => {
    const markup = rollup({
      status: "pass",
      summary: null,
      results: [shapes("pass", [{ message: "Fictional note.", severity: "info" }])],
      processResults: null,
    });

    expect(markup).toContain("app-chip-info");
    expect(visibleText(markup)).toContain(
      `${i18n.t("reviews.checks.status.pass")} · ${i18n.t("reviews.checks.severityCounts.info", { count: 1 })}`,
    );
  });

  it.each([
    ["en", "pass", "Pass · process graph not checked"],
    ["de", "pass", "Bestanden · Prozessgraph nicht geprüft"],
    ["de", "fail", "Fehlgeschlagen · Prozessgraph nicht geprüft"],
  ] as const)(
    "says beside the status that the process graph was left out (%s, %s)",
    async (language, status, words) => {
      await i18n.changeLanguage(language);
      const results = [shapes(status, [])];
      const chip = (processResults: CheckReport["processResults"]) =>
        visibleText(rollup({ status, summary: null, results, processResults })).trim();
      const alone = i18n.t(`reviews.checks.status.${status}`);
      const checks = { checkRunId: "fictional", status, results, processResults: [LEFT_OUT] };
      const review = fictionalReview({ checks });
      const panel = visibleText(renderToStaticMarkup(createElement(ChecksPanel, { review })));

      expect(chip([LEFT_OUT])).toBe(words);
      // A run without the section, or with an unanswered question in it, says nothing of the kind.
      expect(chip(null)).toBe(alone);
      expect(chip([{ ...LEFT_OUT, checkId: "question@1", kind: "competency_question" }])).toBe(alone);
      expect(panel).toContain(words);
      expect(reviewLead(review, []).checks).toMatchObject({ total: 1, notChecked: 0 });
    },
  );

  it("shows a passing check with warnings in the warning look, and one with info only in the info look", () => {
    const warned = list([
      shapes("pass", [
        { message: "A fictional label is long.", severity: "warning" },
        { message: "A fictional note.", severity: "info" },
      ]),
    ]);
    const informed = list([shapes("pass", [{ message: "A fictional note.", severity: "info" }])]);
    const clean = list([shapes("pass", [])]);

    expect(statusChip(warned)).toContain("app-chip-warning");
    expect(statusChip(informed)).toContain("app-chip-info");
    // Their chips say which in words, not by tone alone (#236 visual review, V3).
    expect(visibleText(statusChip(warned)).trim()).toBe(
      [
        i18n.t("reviews.checks.status.pass"),
        i18n.t("reviews.checks.severityCounts.warning", { count: 1 }),
        i18n.t("reviews.checks.severityCounts.info", { count: 1 }),
      ].join(" · "),
    );
    expect(visibleText(statusChip(informed)).trim()).toBe(
      `${i18n.t("reviews.checks.status.pass")} · ${i18n.t("reviews.checks.severityCounts.info", { count: 1 })}`,
    );
    expect(visibleText(statusChip(clean)).trim()).toBe(i18n.t("reviews.checks.status.pass"));
    expect(visibleText(informed)).toContain(`${i18n.t("reviews.checks.severity.info")} A fictional note.`);
    expect(statusChip(clean)).toContain("app-chip-success");
  });

  it("lists an equal message once per severity, never merging a warning into a violation", () => {
    const message = "A fictional benefice repeats its holder.";
    const text = visibleText(
      list([
        shapes("fail", [
          { message, severity: "violation" },
          { message, severity: "violation" },
          { message, severity: "warning" },
        ]),
      ]),
    );

    expect(text.split(message)).toHaveLength(3);
    expect(text).toContain(`${i18n.t("reviews.checks.severity.violation")} ${message}`);
    expect(text).toContain(`${i18n.t("reviews.checks.severity.warning")} ${message}`);
  });

  it.each(["en", "de"])(
    "counts the findings by severity where they fold away, and the unlisted ones apart (%s)",
    async (language) => {
      await i18n.changeLanguage(language);
      // The engine listed two of five findings; a readiness case lists its problems without a severity.
      const truncated = shapes(
        "fail",
        [
          { message: "Fictional A.", severity: "violation" },
          { message: "Fictional B.", severity: "warning" },
        ],
        5,
      );
      const readiness = { ...shapes("fail", [{ message: "Fictional C.", severity: null }]), kind: "shape_terms" };
      const markup = rollup({ status: "fail", summary: null, results: [truncated], processResults: [readiness] });

      expect(markup).toContain("app-chip-danger");
      expect(visibleText(markup).trim()).toBe(
        [
          i18n.t("reviews.checks.status.fail"),
          i18n.t("reviews.checks.severityCounts.violation", { count: 1 }),
          i18n.t("reviews.checks.severityCounts.warning", { count: 1 }),
          i18n.t("reviews.checks.moreFindings", { count: 4 }),
        ].join(" · "),
      );
    },
  );
});
