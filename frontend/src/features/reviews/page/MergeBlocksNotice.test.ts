import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, expect, it } from "vitest";
import { MemoryRouter } from "react-router";
import { NO_FINDINGS, type MaintainedBlock, type MergeBlocks } from "../../../api/content/mergeBlockDecoders";
import i18n from "../../../i18n";
import { EX, fictionalBlockedReview, fictionalReview } from "../state/reviewFixtures";
import { INITIAL_REVIEW_PAGE_STATE } from "../state/reviewPageState";
import DecisionBar from "./DecisionBar";
import MergeBlocksNotice from "./MergeBlocksNotice";

beforeEach(async () => { await i18n.changeLanguage("en"); });

const onChanged = (): void => undefined;

// Spec: FR-MODEL-2 / CU-7: the page names checks, shapes, focus and message before deciding.
it("lists introduced violations and keeps the base's violations collapsed and explicitly non-blocking", () => {
  const markup = renderToStaticMarkup(withWorkspace(createElement(MergeBlocksNotice, { review: fictionalBlockedReview(), technical: false, onChanged })));
  // P2: the decision bar owns this sentence; the notice retains the reasons and fixes.
  expect(markup).not.toContain("This version cannot be merged");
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
  const markup = renderToStaticMarkup(withWorkspace(createElement(MergeBlocksNotice, { review: fictionalBlockedReview(), technical: true, onChanged })));
  expect(markup).toContain(`<code class="break-all font-mono text-xs">&lt;${EX}Benefice&gt;</code>`);
});

// Spec: R-3: pre-existing violations are listed without announcing a block; clean heads need no notice.
it("shows a non-blocking baseline alone, and no notice for a clean head", () => {
  const blocks = fictionalBlockedReview().mergeBlocks;
  const review = fictionalReview({ mergeBlocks: { ...blocks, blocked: false, inconsistencyCheckIds: [], shapeViolations: { ...blocks.shapeViolations, introduced: [], unlistedIntroduced: 0, uncomparedCheckIds: [] } } });
  const markup = renderToStaticMarkup(withWorkspace(createElement(MergeBlocksNotice, { review, technical: false, onChanged })));
  expect(markup).not.toContain("This version cannot be merged");
  expect(markup).toContain("these do not block merging");
  expect(renderToStaticMarkup(withWorkspace(createElement(MergeBlocksNotice, { review: fictionalReview(), technical: false, onChanged })))).toBe("");
});

// Spec: ADR-0044, reviews.md "As built: a merge waits for the items it keeps up to date": each
// item is named with its fix, and the shapes advice to revise is not shown when only they block.
// P2 / Johannes, 5 Nov17:01: the blocking title appears once across the real decision and reasons.
it("names each kept-up-to-date item the merge waits for, with its fix", () => {
  // The bar renders module B's served decisions as they come; it never recounts them.
  const openDecisions = { ...fictionalReview().openDecisions, blocked: true, count: 2, nextStep: "blocked" as const };
  const review = fictionalReview({ openDecisions, mergeBlocks: { ...fictionalReview().mergeBlocks, blocked: true, maintainedItems: [
    { itemId: "guideline-id", name: "Fictional guideline", fix: "rebuild", problem: null },
    { itemId: "summary-id", name: "Fictional summary", fix: "update_from_main", problem: null },
  ] } });
  const markup = renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null,
    createElement(DecisionBar, { review, state: INITIAL_REVIEW_PAGE_STATE, dispatch: onChanged, hasUnresolved: false, unmarked: 0, prefill: "", requested: null, findings: [], onNextOpen: onChanged, onOpenUnit: onChanged, onChanged }),
    createElement(MergeBlocksNotice, { review, technical: false, onChanged }))));
  expect(markup.match(/This version cannot be merged/g)).toHaveLength(1);
  expect(markup).toContain("2 open decisions");
  expect(markup).toContain("Fictional guideline: waits for its rebuild.");
  expect(markup).toContain("Fictional summary: the main version changed what it is built from.");
  expect(markup).toContain("Rebuild on my PC");
  expect(markup).toContain("Update from main");
  expect(markup).not.toContain("Revise the data model");
});

// Spec: ADR-0044, package 2's plan (slice 6): a fix that needs a person's action offers it,
// "Rebuild on my PC" or "Update from main"; a declaration that cannot be built offers neither.
it("offers the action each kept-up-to-date item's fix names", () => {
  const markup = (fix: MaintainedBlock["fix"]) => renderToStaticMarkup(withWorkspace(createElement(MergeBlocksNotice, { technical: false, onChanged, review: fictionalReview({ mergeBlocks: { ...fictionalReview().mergeBlocks, blocked: true, maintainedItems: [
    { itemId: "guideline-id", name: "Fictional guideline", fix, problem: fix === "change_declaration" ? "its step is not merged yet" : null },
  ] } }) })));
  expect(markup("rebuild")).toContain("Rebuild on my PC");
  expect(markup("rebuild")).not.toContain("Update from main");
  expect(markup("update_from_main")).toContain("Update from main");
  expect(markup("change_declaration")).not.toContain("Rebuild on my PC");
  expect(markup("change_declaration")).not.toContain("Update from main");
});

// Spec: RA-5 (package 2's attack list), Sol round 1 S4: the review shows the rebuild's state,
// why it failed in the host PC's own words, and opens its Run.
it("shows the rebuild of the kept-up-to-date items, why it failed, and its Run", () => {
  const blocks = { ...fictionalReview().mergeBlocks, blocked: true, maintainedItems: [
    { itemId: "guideline-id", name: "Fictional guideline", fix: "rebuild" as const, problem: null },
  ] };
  const markup = (maintainedRebuild: MergeBlocks["maintainedRebuild"]) => renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null,
    createElement(MergeBlocksNotice, { technical: false, onChanged, review: fictionalReview({ mergeBlocks: { ...blocks, maintainedRebuild } }) }))));
  const problem = { code: "item_tools_denied", title: "Item tools denied", status: 403, detail: "This PC runs no item tools.", details: {} };
  const failed = markup({ state: "failed", threadId: "rebuild-run", problem });
  expect(failed).toContain("The rebuild failed");
  expect(failed).toContain("This PC runs no item tools.");
  expect(failed).toContain("Open the rebuild");
  expect(failed).toContain("Rebuild on my PC");
  expect(markup({ state: "waiting_for_host", threadId: null, problem: null })).toContain("The rebuild waits for its host&#x27;s PC to come online.");
  expect(markup({ state: "running", threadId: "rebuild-run", problem: null })).toContain("The rebuild is running.");
  expect(markup(null)).not.toContain("Open the rebuild");
});

// Spec: R-3, Sol R1 S1: a check that lists only part of its violations is named as not compared.
it("names checks that could not be compared with the base", () => {
  const blocks = fictionalBlockedReview().mergeBlocks;
  const review = fictionalReview({ mergeBlocks: { ...blocks, blocked: false, inconsistencyCheckIds: [], shapeViolations: { ...NO_FINDINGS, uncomparedCheckIds: ["shapes@big"], nonBlocking: NO_FINDINGS } } });
  const markup = renderToStaticMarkup(withWorkspace(createElement(MergeBlocksNotice, { review, technical: false, onChanged })));
  expect(markup).toContain("Not compared with the base version");
  expect(markup).toContain("shapes@big");
  expect(markup).not.toContain("This version cannot be merged");
});

// Spec: R-3 and D-13: a version no check ran on is blocked until it is checked; the block gives
// that reason with the check beside it (built provisionally, awaiting acceptance), and nothing
// asks to revise the data model.
it("offers to check an unchecked version instead of revising it", () => {
  const openDecisions = { ...fictionalReview().openDecisions, blocked: true, nextStep: "blocked" as const };
  const review = fictionalReview({ openDecisions, actions: fictionalBlockedReview().actions, mergeBlocks: { ...fictionalReview().mergeBlocks, blocked: true, unchecked: true } });
  const markup = renderToStaticMarkup(withWorkspace(createElement(MemoryRouter, null,
    createElement(DecisionBar, { review, state: INITIAL_REVIEW_PAGE_STATE, dispatch: onChanged, hasUnresolved: false, unmarked: 0, prefill: "", requested: null, findings: [], onNextOpen: onChanged, onOpenUnit: onChanged, onChanged }),
    createElement(MergeBlocksNotice, { review, technical: false, onChanged }))));
  const notice = renderToStaticMarkup(withWorkspace(createElement(MergeBlocksNotice, { review, technical: false, onChanged })));
  expect(notice).toContain("This version has not been checked, so it cannot be merged yet.");
  expect(notice).toContain("Check this version");
  expect(markup).not.toContain("Revise the data model");
});
