// @vitest-environment happy-dom
// Spec: #336, reviews.md R-3 and ADR-0044 ("the person's actions sit with the fix that names them"): a block the notice
// lists offers what module B serves as its way on (`merge_blocks.remedies`), by existing names, where the caller may
// take it. Send back opens the decision bar's own form with the block report; Check this version checks the head again;
// in a Run whose step offers a talk, Talk opens it with that report. An unchecked head's check stays with the bar, and
// no request replaces a decision being sent. Real path: the server's merge blocks through the decoder, and the real bar
// and notice joined by the workspace's opener. Doubles: the review's other fields (fixtures), the API calls, the talk,
// and the key `r`, which calls the same opener as the workspace's key handler. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readMergeBlocks } from "../../../api/content/mergeBlockDecoders";
import type { Review } from "../../../api/content/reviewDecoders";
import { decideOnReview } from "../../../api/content/reviewsApi";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { StatementCorrectionContext, type StatementCorrection } from "../../chatReferences";
import { fictionalReview, servedActions } from "../state/reviewFixtures";
import { INITIAL_REVIEW_PAGE_STATE } from "../state/reviewPageState";
import DecisionBar from "./DecisionBar";
import MergeBlocksNotice from "./MergeBlocksNotice";
import { useDecisionOpeners } from "./useDecisionOpeners";

vi.mock("../../../api/content/reviewsApi", async (original) => ({
  ...(await original<object>()),
  checkAgain: vi.fn(() => Promise.resolve()),
  decideOnReview: vi.fn(() => new Promise<never>(() => undefined)),
}));

const NO_FINDINGS = { introduced: [], pre_existing: [], unlisted_introduced: 0, uncompared_check_ids: [] };
const violation = {
  check_id: "shapes@b",
  check_title: "Fictional shapes",
  finding: { focus: "<urn:fictional:Benefice>", rule: null, message: "Name a diocese.", severity: "violation" },
};
// As module B serves them: a head whose one block is a new shapes violation.
const SHAPES_ONLY = {
  blocked: true,
  unchecked: false,
  inconsistency_check_ids: [],
  shape_violations: { ...NO_FINDINGS, introduced: [violation], non_blocking: NO_FINDINGS },
  remedies: { shape_violations: ["request_changes", "rerun_conflict_check"] },
};
// A head no check ran on, whose view also loses a term: its check is the bar's.
const UNCHECKED_AND_VIEW = {
  ...SHAPES_ONLY,
  unchecked: true,
  shape_violations: { ...NO_FINDINGS, non_blocking: NO_FINDINGS },
  document_view: [{ field: "abox_view.evidence.classes.0", term: "urn:fictional:Monk", role: "class" }],
  remedies: { unchecked: ["rerun_conflict_check"], document_view: ["request_changes"] },
};
const blocked = (body: object, nextStep: "blocked" | "check" = "blocked"): Review =>
  fictionalReview({
    actions: servedActions({ merge: "merge_blocked" }),
    openDecisions: { nextStep, approvalItems: [] },
    mergeBlocks: readMergeBlocks(body),
  });

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  await i18n.changeLanguage("en");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

/** The bar and the notice, joined as the review workspace joins them. */
function Page({ review }: { review: Review }) {
  const openers = useDecisionOpeners();
  const bar = createElement(DecisionBar, {
    review,
    state: { ...INITIAL_REVIEW_PAGE_STATE, head: review.head },
    dispatch: () => undefined,
    unmarked: 0,
    prefill: "",
    requested: openers.requested,
    findings: [],
    onOpenUnit: () => undefined,
    onChanged: () => undefined,
  });
  const notice = createElement(MergeBlocksNotice, {
    review,
    technical: false,
    onChanged: () => undefined,
    onOpenDecision: openers.openDecision,
  });
  // The key `r`, as the workspace's key handler asks for it.
  const key = createElement("button", {
    type: "button",
    "aria-label": "key r",
    onClick: () => {
      openers.openDecision("request_changes");
    },
  });
  return createElement("div", null, bar, key, createElement("section", { "aria-label": "notice" }, notice));
}
async function show(review: Review, correction: StatementCorrection | null = null) {
  const page = createElement(
    StatementCorrectionContext.Provider,
    { value: correction },
    createElement(Page, { review }),
  );
  await act(async () => {
    root.render(withWorkspace(createElement(MemoryRouter, null, page)));
    await Promise.resolve();
  });
}
const inNotice = (label: string) =>
  [...host.querySelectorAll('section[aria-label="notice"] button')].find((button) => button.textContent === label);
const anywhere = (label: string) =>
  [...document.body.querySelectorAll("button")].find((button) => button.textContent.trim() === label);
const click = async (button: Element | undefined) => {
  await act(async () => {
    (button as HTMLButtonElement | undefined)?.click();
    await Promise.resolve();
  });
};

it("sends a new shapes violation back through the bar's own form, with the block report", async () => {
  await show(blocked(SHAPES_ONLY));
  expect(inNotice("Check this version")).toBeDefined();
  expect(inNotice("Talk with the agent")).toBeUndefined();
  expect(host.querySelector("textarea")).toBeNull();
  await click(inNotice("Send back"));
  const form = host.querySelector("textarea");
  expect(form?.getAttribute("placeholder")).toBe("What should change?");
  expect(form?.value).toContain("Name a diocese.");
});

it("opens the Run's talk with the block report", async () => {
  const correct = vi.fn();
  await show(blocked(SHAPES_ONLY), { correct });
  await click(inNotice("Talk with the agent"));
  expect(correct).toHaveBeenCalledWith(expect.stringContaining("Name a diocese."));
});

it("leaves an unchecked head's check to the bar, and offers no talk with nothing to report", async () => {
  await show(blocked(UNCHECKED_AND_VIEW, "check"), { correct: vi.fn() });
  expect(inNotice("Send back")).toBeDefined();
  expect(inNotice("Check this version")).toBeUndefined();
  expect(inNotice("Talk with the agent")).toBeUndefined();
});

it("replaces no decision being sent, from the notice or by key", async () => {
  await show(blocked(SHAPES_ONLY));
  await click(anywhere("More"));
  await click(anywhere("Scrap"));
  const reason = host.querySelector("textarea");
  if (reason === null) throw new Error("No scrap form");
  Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(reason, "A fictional duplicate.");
  await act(async () => {
    reason.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
  await click(host.querySelector('button[type="submit"]') ?? undefined);
  expect(vi.mocked(decideOnReview)).toHaveBeenCalledTimes(1);
  await click(inNotice("Send back"));
  await click(host.querySelector('button[aria-label="key r"]') ?? undefined);
  expect(host.querySelector("textarea")?.getAttribute("placeholder")).toBe("Why scrap it?");
  expect(host.querySelector("textarea")?.value).toBe("A fictional duplicate.");
});

it("shows a remedy only where module B serves it and the caller may take it", async () => {
  const review = blocked(SHAPES_ONLY);
  await show({ ...review, actions: servedActions({ merge: "merge_blocked", request_changes: "curates_none" }) });
  expect(inNotice("Send back")).toBeUndefined();
  expect(inNotice("Check this version")).toBeDefined();
  await show({ ...review, mergeBlocks: { ...review.mergeBlocks, remedies: {} } });
  expect(inNotice("Send back")).toBeUndefined();
  expect(inNotice("Check this version")).toBeUndefined();
});
