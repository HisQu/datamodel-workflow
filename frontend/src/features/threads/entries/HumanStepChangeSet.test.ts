// @vitest-environment happy-dom
// Spec: Demo 1's review (Sol, P2-2) and the orchestrator's brief of 4 Nov: a `review_output` step over a change set
// showed only "Open review", so the person reviewed on another page and came back to confirm. ADR-0031 D4 and
// IM-THREAD: "A review is a step of its Run and opens there, never as a separate page". The step shows the changed
// items as the Reviews page shows them and the check summary with its flags, above its own Confirm. Fictional data only.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { Review } from "../../../api/content/reviewDecoders";
import { getReview } from "../../../api/content/reviewsApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

vi.mock("../../../api/content/reviewsApi", () => ({ getReview: vi.fn() }));

const QUESTION = "Which benefices did a fictional cleric of Sonstwo hold?";
const FLAG = "May be duplicated by: Which benefices did a cleric hold?";

it.each(["en", "de"])("shows the drafted questions and their checks in the step, with no way off to another page (%s)", async (language) => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  // The drafted change set's review as the server sends it, with only what a step's view reads.
  const review = {
    reviewSubject: null,
    changeSet: { changeSetId: "cs-questions", projectId: "fictional-project", title: "Drafted questions", state: "open", openedBy: "agent", openedAt: "2026-11-04T01:00:00Z", history: [], originThreadEntries: [] },
    head: "h1",
    items: [{ kind: "competency_question", itemId: "q1", change: "added", name: QUESTION, oldReference: null, newReference: "q1@b", triples: null, changedFields: null }],
    checks: {
      checkRunId: "run", status: "fail", processResults: null,
      results: [{ checkId: "q1@b", kind: "competency_question", status: "fail", title: QUESTION, summary: "A possible duplicate.", findingMessages: [FLAG], findingCount: 1, ruleSet: null }],
    },
    conflictCheck: null,
    summary: { coverage: [], uncovered: [], callerCurates: [], callerCovered: [] },
  } as unknown as Review;
  vi.mocked(getReview).mockResolvedValue(review);
  const payload = {
    kind: "human_step_requested", step: "fictional-review-questions@1", step_key: "review", instructions: "",
    inputs: [{ slot: "change_set", from_entry: 3, part: null, text: "Change set cs-questions", value: { output_kind: "change_set", change_set_id: "cs-questions", collection: "content" } }],
    response: { kind: "review_output", input: "change_set", comment: "optional" },
  } as unknown as HumanStepRequestedPayload;
  const context = { threadId: "fictional-thread", overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} }, nameOf: () => "Hanna" } as unknown as ThreadContextValue;
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage(language);
    await act(async () => {
      root.render(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepAnswer, { entry: { number: 4 } as ThreadEntry, payload }))));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expect(getReview).toHaveBeenCalledWith("cs-questions", expect.anything());
    expect(container.textContent).toContain(i18n.t("reviews.curation.itemSentence.added", { name: QUESTION }));
    expect(container.textContent).toContain(i18n.t("reviews.checks.title"));
    expect(container.textContent).toContain(FLAG);
    expect(container.querySelector('a[href="/reviews/cs-questions"]')).toBeNull();
    expect([...container.querySelectorAll("button")].some((button) => button.textContent === i18n.t("threads.humanStep.confirm"))).toBe(true);
  } finally {
    await act(async () => { root.unmount(); await Promise.resolve(); });
    await i18n.changeLanguage("en");
  }
});
