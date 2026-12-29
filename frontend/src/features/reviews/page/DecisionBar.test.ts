// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { checkAgain, mergeReview, resubmitChangeSet } from "../../../api/content/reviewsApi";
import type { Review } from "../../../api/content/reviewDecoders";
import { UiErrorException } from "../../../errors/uiError";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { fictionalReview, servedActions } from "../state/reviewFixtures";
import { INITIAL_REVIEW_PAGE_STATE } from "../state/reviewPageState";
import DecisionBar from "./DecisionBar";

/**
 * Spec: the decision bar is the review's one answer to what to do now (3 Dec, IM-DATA-MODEL: "first: What to do here
 * now"; 8 Dec walk: the page said it four times, with "2 open decisions" that one check settled). An unchecked version is
 * checked as the review opens, once, for whoever may check it (the orchestrator's decision of 8 Dec, within R-3); a reader
 * who may not check sees the sentence alone; "Check this version" is offered where that start failed, and why it failed
 * is said at once (rule.dmw-product-defaults: never stuck on an unexplained refusal). Fictional data.
 */

vi.mock("../../../api/content/reviewsApi", async (original) => ({
  ...(await original<object>()),
  checkAgain: vi.fn(),
  mergeReview: vi.fn(),
  resubmitChangeSet: vi.fn(),
}));
const merged = vi.mocked(mergeReview);
const started = vi.mocked(checkAgain);
const resubmitted = vi.mocked(resubmitChangeSet);

const unchecked = (mayCheck: boolean): Review =>
  fictionalReview({
    openDecisions: { nextStep: "check", approvalItems: [] },
    actions: servedActions({
      merge: "merge_blocked",
      ...(mayCheck ? {} : { rerun_conflict_check: "missing_permission" }),
    }),
    mergeBlocks: { ...fictionalReview().mergeBlocks, blocked: true, unchecked: true },
  });

let container: HTMLDivElement;
let root: Root;
const onChanged = vi.fn();
const bar = (review: Review, readableRun?: string) =>
  withWorkspace(
    createElement(
      MemoryRouter,
      null,
      createElement(DecisionBar, {
        review,
        state: INITIAL_REVIEW_PAGE_STATE,
        dispatch: () => undefined,
        unmarked: 0,
        prefill: "",
        requested: null,
        findings: [],
        readableRun,
        onOpenUnit: () => undefined,
        onChanged,
      }),
    ),
  );
const show = async (review: Review, readableRun?: string) => {
  await act(async () => {
    root.render(bar(review, readableRun));
    await Promise.resolve();
  });
};
const buttonNamed = (name: string) =>
  [...container.querySelectorAll("button")].some((button) => button.textContent.trim() === name);

beforeEach(async () => {
  await i18n.changeLanguage("en");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

it("checks an unchecked version as it opens, once, and says so instead of counting decisions", async () => {
  let finish: () => void = () => undefined;
  started.mockReturnValue(
    new Promise<void>((resolve) => {
      finish = resolve;
    }),
  );
  const review = unchecked(true);
  await show(review);
  expect(container.textContent).toContain("Checking this version");
  expect(container.textContent).not.toMatch(/open decision/);
  expect(buttonNamed("Check this version")).toBe(false);

  await show({ ...review });
  await act(async () => {
    finish();
    await Promise.resolve();
  });
  await show({ ...review });
  expect(started).toHaveBeenCalledTimes(1);
  expect(started).toHaveBeenCalledWith(review.changeSet.changeSetId, { once: true });
  expect(onChanged).toHaveBeenCalledTimes(1);
});

it("checks a newer unchecked version that arrives while the older one is checked, once that check ends", async () => {
  let finish: () => void = () => undefined;
  started.mockReturnValueOnce(
    new Promise<void>((resolve) => {
      finish = resolve;
    }),
  );
  const older = unchecked(true);
  await show(older);
  await show({ ...older, head: "b".repeat(40) });
  expect(started).toHaveBeenCalledTimes(1);

  await act(async () => {
    finish();
    await Promise.resolve();
  });
  expect(started).toHaveBeenCalledTimes(2);
});

it("starts nothing for a reader who may not check, and offers no button", async () => {
  await show(unchecked(false));
  expect(started).not.toHaveBeenCalled();
  expect(container.textContent).toContain("This version has not been checked yet.");
  expect(buttonNamed("Check this version")).toBe(false);
});

it("offers Check this version where the version's own check failed, and says why at once", async () => {
  const engineDown = {
    kind: "problem" as const,
    problem: {
      type: "urn:dmw:error:dependency_unavailable",
      title: "Dependency unavailable",
      status: 503,
      detail: "The fictional check engine did not answer.",
      instance: "/",
      code: "dependency_unavailable",
      requestId: "",
      details: {},
    },
  };
  started.mockRejectedValueOnce(new UiErrorException(engineDown));
  await show(unchecked(true));
  await act(async () => {
    await Promise.resolve();
  });
  expect(started).toHaveBeenCalledTimes(1);
  expect(buttonNamed("Check this version")).toBe(true);
  expect(container.textContent).toContain("A service DMW needs is not available right now");
  expect(container.textContent).toContain("The fictional check engine did not answer.");
});

it("names the sections the one confirmation covers, without a number, and leads with the merge", async () => {
  const review = fictionalReview({ openDecisions: { nextStep: "confirm", approvalItems: [] } });
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(DecisionBar, {
            review,
            state: INITIAL_REVIEW_PAGE_STATE,
            dispatch: () => undefined,
            unmarked: 0,
            prefill: "",
            requested: null,
            findings: [
              { key: "term:a", name: "petitioner" },
              { key: "affected:b", name: "A fictional petition" },
            ],
            onOpenUnit: () => undefined,
            onChanged,
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  expect(container.textContent).toContain(
    "Before merging, confirm once what is still open: petitioner, A fictional petition",
  );
  expect(container.textContent).not.toMatch(/\d+ (open decision|finding)/);
  expect(buttonNamed("Next unresolved section")).toBe(false);
  expect(started).not.toHaveBeenCalled();
});

// Spec: 14 Dec (Johannes, "is this not redundant?"): a sent-back change set waits for its revision, which puts it in
// review again by itself; where its proposer hands it in by hand, Resubmit is one click, with no form.
it("says a sent-back change set waits for its revision, and resubmits in one click", async () => {
  resubmitted.mockResolvedValue(undefined);
  const base = fictionalReview();
  const review = fictionalReview({
    changeSet: { ...base.changeSet, state: "sent_back" },
    actions: servedActions({
      merge: "change_set_state",
      approve: "change_set_state",
      request_changes: "change_set_state",
      resubmit: null,
    }),
  });
  await show(review);
  expect(container.textContent).toContain("Sent back: it is in review again once its revision arrives.");
  const resubmit = [...container.querySelectorAll("button")].find(
    (button) => button.textContent.trim() === "Resubmit for review",
  );
  await act(async () => {
    resubmit?.click();
    await Promise.resolve();
  });
  expect(resubmitted).toHaveBeenCalledExactlyOnceWith(review.changeSet.changeSetId, expect.any(String));
  expect(container.querySelector("textarea")).toBeNull();
});

// Spec: the owner, 14 Dec, of the merge form ("is this not redundant?"), and the standing rule of no extra confirmation
// by default: "Merge this version" merges at once, with DMW's proposed versions and no reason of the person's; a note or
// other versions open behind "Merge with a note…". It and Scrap share one "More", so the bar keeps one line (F7, 15 Dec).
it("merges in one click, and opens the form only behind More, Merge with a note", async () => {
  merged.mockResolvedValue(fictionalReview());
  const base = fictionalReview();
  const review = fictionalReview({
    actions: servedActions({ merge: null }),
    openFindings: { ...base.openFindings, needsAcknowledgement: false },
    openDecisions: { nextStep: "merge", approvalItems: [] },
  });
  const opened = { ...INITIAL_REVIEW_PAGE_STATE, head: review.head };
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(DecisionBar, {
            review,
            state: opened,
            dispatch: () => undefined,
            unmarked: 0,
            prefill: "",
            requested: null,
            findings: [],
            onOpenUnit: () => undefined,
            onChanged,
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  const merge = [...container.querySelectorAll("button")].find(
    (button) => button.textContent.trim() === "Merge this version",
  );
  await act(async () => {
    merge?.click();
    await Promise.resolve();
  });
  expect(merged).toHaveBeenCalledExactlyOnceWith(
    review.changeSet.changeSetId,
    expect.objectContaining({ reviewedHead: review.head, reason: "Merged as proposed.", versionBump: null }),
  );
  expect(container.querySelector("textarea")).toBeNull();

  const button = (text: string) =>
    [...document.body.querySelectorAll("button")].find((candidate) => candidate.textContent.trim() === text);
  expect(button("Merge with a note…")).toBeUndefined();
  expect(button("Scrap")).toBeUndefined();
  await act(async () => {
    button("More")?.click();
    await Promise.resolve();
  });
  const withNote = button("Merge with a note…");
  expect(button("Scrap")).toBeDefined();
  await act(async () => {
    withNote?.click();
    await Promise.resolve();
  });
  expect(container.querySelector("textarea")?.getAttribute("placeholder")).toBe("Why merge this version? (optional)");
  expect(merged).toHaveBeenCalledTimes(1);
});

// Spec: the image re-check of 15 Dec (R3): with the send-back form open, "Merge this version" kept its primary fill above
// "What should change?" and the bar's "Send back" looked untouched. While a form is open, its own submit is the one
// primary action, and the bar's button for it reads as the open one.
it("leaves the open form's submit the only primary action, and marks the bar's button for it as open", async () => {
  const base = fictionalReview();
  const review = fictionalReview({
    actions: servedActions({ merge: null }),
    openFindings: { ...base.openFindings, needsAcknowledgement: false },
    openDecisions: { nextStep: "merge", approvalItems: [] },
  });
  await act(async () => {
    root.render(
      withWorkspace(
        createElement(
          MemoryRouter,
          null,
          createElement(DecisionBar, {
            review,
            state: { ...INITIAL_REVIEW_PAGE_STATE, head: review.head },
            dispatch: () => undefined,
            unmarked: 0,
            prefill: "",
            requested: null,
            findings: [],
            onOpenUnit: () => undefined,
            onChanged,
          }),
        ),
      ),
    );
    await Promise.resolve();
  });
  const primaries = () =>
    [...container.querySelectorAll("button.app-button-primary")].map((button) => button.textContent.trim());
  expect(primaries()).toEqual(["Merge this version"]);
  const sendBack = [...container.querySelectorAll("button")].find(
    (button) => button.textContent.trim() === "Send back",
  );
  await act(async () => {
    sendBack?.click();
    await Promise.resolve();
  });
  expect(primaries()).toEqual(["Send back"]);
  expect(sendBack?.getAttribute("aria-expanded")).toBe("true");
  expect(sendBack?.classList.contains("app-button-primary")).toBe(false);
  expect(container.querySelector("textarea")).not.toBeNull();
});

// Spec: P-B, something unavailable says why: while the step that decides the change set takes no answer (module C's
// refusal of every decision), the bar says that in one line, not a next step nobody can take; the Run is linked only
// for someone who can read it.
const undecidable = (state: "open" | "sent_back" = "open") => {
  const refusal = "step_not_answerable" as const;
  return fictionalReview({
    changeSet: { ...fictionalReview().changeSet, state },
    actions: servedActions({ approve: refusal, request_changes: refusal, scrap: refusal, merge: refusal }),
    openDecisions: { nextStep: "approvals", approvalItems: [] },
  });
};
const barText = () => container.querySelector("[data-decision-bar]")?.textContent;
const runLink = () => container.querySelector("[data-decision-bar] a")?.getAttribute("href");

it("says in one line that a review can't be decided now, in both languages, with no action", async () => {
  await show(undecidable());
  expect(barText()).toBe("This review can't be decided right now.");
  expect(container.querySelector("button, a")).toBeNull();
  await act(async () => {
    await i18n.changeLanguage("de");
  });
  expect(barText()).toBe("Über dieses Review kann derzeit nicht entschieden werden.");
});

it("links the deciding Run beside that line for someone who can read it", async () => {
  await show(undecidable(), "run-1");
  expect(barText()).toBe("This review can't be decided right now. Open the Run");
  expect(runLink()).toBe("/threads/run-1");
});

it("keeps the next step while the step takes a decision, and what a sent-back change set waits for", async () => {
  await show(fictionalReview({ openDecisions: { nextStep: "blocked", approvalItems: [] } }), "run-1");
  expect(barText()).not.toContain("can't be decided");
  expect(runLink()).toBeUndefined();
  await show(undecidable("sent_back"), "run-1");
  expect(barText()).toBe("Sent back: it is in review again once its revision arrives.");
});

it("still offers the check that failed, and why, on a version whose review can't be decided now", async () => {
  started.mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  await show({ ...undecidable(), openDecisions: { nextStep: "check", approvalItems: [] } });
  await act(async () => {
    await Promise.resolve();
  });
  expect(barText()).toContain("This review can't be decided right now.");
  expect(buttonNamed("Check this version")).toBe(true);
});
