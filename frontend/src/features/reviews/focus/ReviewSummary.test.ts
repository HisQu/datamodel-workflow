// Spec: the 14 Dec image check (N2, N42): "Look at the 4 changes below." sat on top of the changed terms, and the merged
// review page named its change set twice. The terms follow the decision bar, so no link points at them; where the page's
// own header names the change set, the summary does not name it again; in a Run's step, whose details fold below, it does.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeAll, expect, it } from "vitest";
import type { CheckResult, CheckStatus } from "../../../api/content/reviewDecoders";
import type { ReviewUnit } from "../../../api/content/curationApi";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import type { OutlineRow } from "../outline/reviewOutline";
import { EX, fictionalReview } from "../state/reviewFixtures";
import ReviewSummary from "./ReviewSummary";

beforeAll(async () => {
  await i18n.changeLanguage("en");
});

const key = `term:${EX}Monk`;
const unit: ReviewUnit = {
  key,
  kind: "term",
  digest: key,
  items: [],
  change: "changed",
  term: `${EX}Monk`,
  termKind: null,
  addedTriples: [],
  removedTriples: [],
  addedCount: 0,
  removedCount: 0,
  bulkRefusal: null,
};
const ROWS: readonly OutlineRow[] = [
  {
    key,
    unit,
    group: "terms",
    name: "Monk",
    level: null,
    candidatesToResolve: 0,
    myMark: null,
    markedBy: [],
    needsMe: true,
  },
];

const shown = (headed: boolean, review = fictionalReview()) =>
  renderToStaticMarkup(
    withWorkspace(
      createElement(
        MemoryRouter,
        null,
        createElement(ReviewSummary, {
          review,
          rows: ROWS,
          headed,
          onOpenUnit: () => undefined,
        }),
      ),
    ),
  );

it("names the change set only where no header does, and points no link at the terms that follow", () => {
  const title = fictionalReview().changeSet.title;
  expect(shown(true)).not.toContain(`>${title}</h3>`);
  expect(shown(false)).toContain(`>${title}</h3>`);
  expect(shown(true)).not.toMatch(/changes? below/);
});

// Spec: content.md D-10: a question without an expected answer never passes. The walk of 23 Dec showed "All 6 checks
// passed" above a list of six with a question "Not checked" among them.
// Spec: checks.md, Status: `fail` ran to the end and found problems, `cannot_run` did not run, or not to the end. So a
// check that could not run is counted apart, in the checks list's word: every mix of the four, then the plurals.
it.each([
  [["pass"], "The one check passed.", "Die eine Prüfung ist bestanden."],
  [["fail"], "The one check failed.", "Die eine Prüfung ist fehlgeschlagen."],
  [["cannot_run"], "0 of 1 check passed. 1 could not run.", "0 von 1 Prüfung bestanden. 1 war nicht ausführbar."],
  [["not_checked"], "0 of 1 check passed. 1 was not checked.", "0 von 1 Prüfung bestanden. 1 wurde nicht geprüft."],
  [["pass", "fail"], "1 of 2 checks failed.", "1 von 2 Prüfungen fehlgeschlagen."],
  [
    ["pass", "cannot_run"],
    "1 of 2 checks passed. 1 could not run.",
    "1 von 2 Prüfungen bestanden. 1 war nicht ausführbar.",
  ],
  [
    ["pass", "not_checked"],
    "1 of 2 checks passed. 1 was not checked.",
    "1 von 2 Prüfungen bestanden. 1 wurde nicht geprüft.",
  ],
  [
    ["fail", "cannot_run"],
    "1 of 2 checks failed. 1 could not run.",
    "1 von 2 Prüfungen fehlgeschlagen. 1 war nicht ausführbar.",
  ],
  [
    ["fail", "not_checked"],
    "1 of 2 checks failed. 1 was not checked.",
    "1 von 2 Prüfungen fehlgeschlagen. 1 wurde nicht geprüft.",
  ],
  [
    ["cannot_run", "not_checked"],
    "0 of 2 checks passed. 1 could not run. 1 was not checked.",
    "0 von 2 Prüfungen bestanden. 1 war nicht ausführbar. 1 wurde nicht geprüft.",
  ],
  [
    ["pass", "fail", "cannot_run"],
    "1 of 3 checks failed. 1 could not run.",
    "1 von 3 Prüfungen fehlgeschlagen. 1 war nicht ausführbar.",
  ],
  [
    ["pass", "fail", "not_checked"],
    "1 of 3 checks failed. 1 was not checked.",
    "1 von 3 Prüfungen fehlgeschlagen. 1 wurde nicht geprüft.",
  ],
  [
    ["pass", "cannot_run", "not_checked"],
    "1 of 3 checks passed. 1 could not run. 1 was not checked.",
    "1 von 3 Prüfungen bestanden. 1 war nicht ausführbar. 1 wurde nicht geprüft.",
  ],
  [
    ["fail", "cannot_run", "not_checked"],
    "1 of 3 checks failed. 1 could not run. 1 was not checked.",
    "1 von 3 Prüfungen fehlgeschlagen. 1 war nicht ausführbar. 1 wurde nicht geprüft.",
  ],
  [
    ["pass", "fail", "cannot_run", "not_checked"],
    "1 of 4 checks failed. 1 could not run. 1 was not checked.",
    "1 von 4 Prüfungen fehlgeschlagen. 1 war nicht ausführbar. 1 wurde nicht geprüft.",
  ],
  [
    ["cannot_run", "cannot_run"],
    "0 of 2 checks passed. 2 could not run.",
    "0 von 2 Prüfungen bestanden. 2 waren nicht ausführbar.",
  ],
  [["pass", "pass"], "All 2 checks passed.", "Alle 2 Prüfungen bestanden."],
  [
    ["pass", "pass", "not_checked"],
    "2 of 3 checks passed. 1 was not checked.",
    "2 von 3 Prüfungen bestanden. 1 wurde nicht geprüft.",
  ],
  [
    ["pass", "fail", "not_checked", "not_checked"],
    "1 of 4 checks failed. 2 were not checked.",
    "1 von 4 Prüfungen fehlgeschlagen. 2 wurden nicht geprüft.",
  ],
] as const)(
  "counts what passed, failed, could not run and was not checked apart: %j",
  async (statuses, english, german) => {
    const results = statuses.map(
      (status: CheckStatus) => ({ status, findings: [], findingCount: 0 }) as unknown as CheckResult,
    );
    const review = fictionalReview({ checks: { checkRunId: "run", status: "pass", results, processResults: null } });
    // The next fact follows at once, so the line says these sentences and none beside them.
    const line = (sentences: string) => `${sentences} ${i18n.t("reviews.lead.usersToLook", { count: 2 })}`;
    expect(shown(true, review)).toContain(line(english));
    await i18n.changeLanguage("de");
    expect(shown(true, review)).toContain(line(german));
    await i18n.changeLanguage("en");
  },
);
