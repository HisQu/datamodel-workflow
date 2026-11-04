import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it } from "vitest";
import i18n from "../../../i18n";
import { EX, fictionalBlockedReview, fictionalReview } from "../state/reviewFixtures";
import MergeBlocksNotice from "./MergeBlocksNotice";

beforeEach(async () => { await i18n.changeLanguage("en"); });

// Spec: FR-MODEL-2 / CU-7: the page names checks, shapes, focus and message before deciding.
it("lists introduced violations and keeps the base's violations collapsed and explicitly non-blocking", () => {
  const markup = renderToStaticMarkup(createElement(MergeBlocksNotice, { review: fictionalBlockedReview(), technical: false }));
  expect(markup).toContain("This version cannot be merged");
  expect(markup).toContain("<li>Consistency</li>");
  expect(markup).toContain("Fictional shapes");
  expect(markup).toContain("Benefice");
  expect(markup).toContain("Name a diocese.");
  expect(markup).toContain("<details");
  expect(markup).not.toContain("<details open");
  expect(markup).toContain("Already in the base version; these do not block merging:");
  expect(markup).toContain("Name a founder.");
  expect(markup).not.toContain("<code");
});

// Spec: CU-3: full IRIs in the report follow the review's existing technical-details state.
it("shows the full focus only in technical details", () => {
  const markup = renderToStaticMarkup(createElement(MergeBlocksNotice, { review: fictionalBlockedReview(), technical: true }));
  expect(markup).toContain(`<code class="break-all font-mono text-xs">&lt;${EX}Benefice&gt;</code>`);
});

// Spec: R-3: pre-existing violations are listed without announcing a block; clean heads need no notice.
it("shows a non-blocking baseline alone, and no notice for a clean head", () => {
  const blocks = fictionalBlockedReview().mergeBlocks;
  const review = fictionalReview({ mergeBlocks: { ...blocks, blocked: false, inconsistencyCheckIds: [], shapeViolations: { ...blocks.shapeViolations, introduced: [], unlistedIntroduced: 0, uncomparedCheckIds: [] } } });
  const markup = renderToStaticMarkup(createElement(MergeBlocksNotice, { review, technical: false }));
  expect(markup).not.toContain("This version cannot be merged");
  expect(markup).toContain("these do not block merging");
  expect(renderToStaticMarkup(createElement(MergeBlocksNotice, { review: fictionalReview(), technical: false }))).toBe("");
});

// Spec: R-3, Sol R1 S1: a check that lists only part of its violations is named as not compared.
it("names checks that could not be compared with the base", () => {
  const blocks = fictionalBlockedReview().mergeBlocks;
  const review = fictionalReview({ mergeBlocks: { ...blocks, blocked: false, inconsistencyCheckIds: [], shapeViolations: { introduced: [], preExisting: [], unlistedIntroduced: 0, uncomparedCheckIds: ["shapes@big"] } } });
  const markup = renderToStaticMarkup(createElement(MergeBlocksNotice, { review, technical: false }));
  expect(markup).toContain("Not compared with the base version");
  expect(markup).toContain("shapes@big");
  expect(markup).not.toContain("This version cannot be merged");
});
