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
it.each([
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
] as const)("counts no unchecked question as passed: %j", async (statuses, english, german) => {
  const results = statuses.map(
    (status: CheckStatus) => ({ status, findings: [], findingCount: 0 }) as unknown as CheckResult,
  );
  const review = fictionalReview({ checks: { checkRunId: "run", status: "pass", results, processResults: null } });
  expect(shown(true, review)).toContain(english);
  await i18n.changeLanguage("de");
  expect(shown(true, review)).toContain(german);
  await i18n.changeLanguage("en");
});
