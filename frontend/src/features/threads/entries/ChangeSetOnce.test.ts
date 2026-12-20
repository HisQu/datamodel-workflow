// @vitest-environment happy-dom
// Spec: usability round 6 on the b88 sandbox, P2 (4 Nov 21:30 brief, item 3; Johannes 16:32: small things tonight): the
// same change set was drawn in full three times in a Run (save #77, coverage #82, the review). It is drawn once, in the
// review that shows it; an earlier step's result is one line that links there: to the current step when that is the
// review, else to the review's entry. A change set no review shows yet stays drawn where it was made.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, StepOutputPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { appPaths } from "../../../shared/routing/appPaths";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { changeSetReviews } from "./changeSetReviews";
import { entry, THREAD } from "./logFixtures";
import { StepOutputBody } from "./TurnEntries";

const context = vi.hoisted(() => ({
  threadId: "",
  overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
  outputsInStep: new Set<number>(),
  requestInStep: null as number | null,
  currentStep: { current: null },
  changeSetReviewAt: (_changeSetId: string): number | null => null,
  changeSetOutputAt: () => null,
}));
vi.mock("../page/threadPageContext", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useThreadContext: () => context,
}));
vi.mock("../../reviews", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  ReviewedChangeSet: () => "the change set in full",
}));

const SAVED: StepOutputPayload = {
  kind: "step_output",
  turn_id: "turn-save",
  part: "result",
  output: { output_kind: "change_set", change_set_id: "change-1", head: "head-1", collection: "project_content" },
} as unknown as StepOutputPayload;

let host: HTMLDivElement;
let root: Root;

beforeAll(async () => {
  await i18n.changeLanguage("de");
});
beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  context.threadId = THREAD;
  context.requestInStep = null;
  context.changeSetReviewAt = () => null;
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
});

async function show(): Promise<void> {
  await act(async () => {
    // The Run view provides its context to every entry; the entry link reads it as the view does.
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          ThreadContext.Provider,
          { value: context as unknown as ThreadContextValue },
          createElement(StepOutputBody, { payload: SAVED, entry: 77 }),
        ),
      ),
    );
    await Promise.resolve();
  });
}

it("draws a change set a later review shows as one line that links to that review's entry", async () => {
  context.changeSetReviewAt = (id) => (id === "change-1" ? 90 : null);

  await show();

  expect(host.textContent).not.toContain("the change set in full");
  expect(host.textContent).toContain(i18n.t("threads.output.changeSetProposed"));
  expect(host.querySelector(`a[href="${appPaths.thread(THREAD, 90)}"]`)).not.toBeNull();
  // links to the current step when the current step is the review.
  context.changeSetReviewAt = () => 90;
  context.requestInStep = 90;

  await show();

  expect(host.textContent).not.toContain("the change set in full");
  expect(host.textContent).toContain(i18n.t("threads.current.goTo"));
});

it("draws a change set in full where it was made while no review shows it", async () => {
  await show();

  expect(host.textContent).toContain("the change set in full");
});

it("finds the review that shows a change set among a Run's entries", () => {
  const review = entry(90, {
    kind: "human_step_requested",
    step_key: "review",
    instructions: "",
    response: { kind: "review_output", input: "change" },
    inputs: [
      {
        slot: "change",
        from_entry: 85,
        text: "",
        value: { output_kind: "change_set", change_set_id: "change-1", head: "head-3", collection: "project_content" },
      },
    ],
  } as unknown as HumanStepRequestedPayload);
  const other: ThreadEntry = entry(91, { kind: "message", text: "Fictional.", mentions: [] });

  expect(changeSetReviews([review, other]).get("change-1")).toEqual([90]);
  expect(changeSetReviews([other]).get("change-1")).toBeUndefined();
  // Spec: Sol r1 S1: the standard library's "Review the change" answers with `review_change_set`; its curator's review
  // draws the change set, so it counts as the review too.
  // finds a curator's change set review among a Run's entries.
  {
    const review = entry(90, {
      kind: "human_step_requested",
      step_key: "review",
      instructions: "",
      response: { kind: "review_change_set", input: "change" },
      inputs: [
        {
          slot: "change",
          from_entry: 85,
          text: "",
          value: {
            output_kind: "change_set",
            change_set_id: "change-1",
            head: "head-3",
            collection: "project_content",
          },
        },
      ],
    } as unknown as HumanStepRequestedPayload);

    expect(changeSetReviews([review]).get("change-1")).toEqual([90]);
  }
});
