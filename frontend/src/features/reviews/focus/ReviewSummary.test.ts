// Spec: the 14 Dec image check (N2, N42): "Look at the 4 changes below." sat on top of the changed terms, and the merged
// review page named its change set twice. The terms follow the decision bar, so no link points at them; where the page's
// own header names the change set, the summary does not name it again; in a Run's step, whose details fold below, it does.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { beforeAll, expect, it } from "vitest";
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

const shown = (headed: boolean) =>
  renderToStaticMarkup(
    withWorkspace(
      createElement(
        MemoryRouter,
        null,
        createElement(ReviewSummary, {
          review: fictionalReview(),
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
