// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
// Spec: Demo 1's review (Sol, P2-2) and the orchestrator's brief of 4 Nov: a `review_output` step over a change set
// showed only "Open review", so the person reviewed on another page and came back to confirm. ADR-0031 D4 and
// IM-THREAD: "A review is a step of its Run and opens there, never as a separate page". The step shows the drafted
// questions as the Reviews page shows them, the evidence the drafting step gives them in the change set's
// description (`draft-competency-questions.md`, 6), and the head's checks, above its own Confirm; it changes nothing
// itself (Sol R1 3). Fictional data only.
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import type { Review } from "../../../api/content/reviewDecoders";
import { NO_FINDINGS } from "../../../api/content/mergeBlockDecoders";
import { getReview } from "../../../api/content/reviewsApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

vi.mock("../../../api/content/reviewsApi", () => ({ getReview: vi.fn() }));

const QUESTION = "Which benefices did a fictional cleric of Sonstwo hold?";
const EVIDENCE = 'Rests on entry 1/1, "de prov. capel. in Sonstwo": the research intent asks who held which benefice.';
const FINDING = "Question has no answer in the test data.";

// The drafted change set's review as the server sends it, with only what a step's view reads. Its review step waits,
// and the viewer curates the question: the Reviews page would offer to consolidate it.
const review = {
  reviewSubject: { threadId: "fictional-thread", stepKey: "curate" },
  changeSet: {
    changeSetId: "cs-questions",
    projectId: "fictional-project",
    title: "Drafted questions",
    description: EVIDENCE,
    state: "open",
    openedBy: "agent",
    openedAt: "2026-11-04T01:00:00Z",
    history: [],
    originThreadEntries: [],
  },
  head: "h1",
  items: [
    {
      kind: "competency_question",
      itemId: "q1",
      change: "added",
      name: QUESTION,
      oldReference: null,
      newReference: "q1@b",
      triples: null,
      changedFields: null,
      librarySource: null,
    },
  ],
  checks: {
    checkRunId: "run",
    status: "fail",
    processResults: null,
    results: [
      {
        checkId: "q1@b",
        kind: "competency_question",
        status: "fail",
        title: QUESTION,
        summary: "Not answered.",
        findings: [{ message: FINDING, severity: "violation" }],
        findingCount: 1,
        ruleSet: null,
        consolidation: null,
      },
    ],
  },
  conflictCheck: null,
  mergeBlocks: { shapeViolations: { ...NO_FINDINGS, nonBlocking: NO_FINDINGS } },
  summary: {
    coverage: [],
    uncovered: [],
    callerCurates: [{ kind: "competency_question", itemId: "q1" }],
    callerCovered: [],
    callerOwnWork: [],
  },
} as unknown as Review;

it.each(["en", "de"])(
  "shows the drafted questions, their evidence and checks in the step, and only shows them (%s)",
  async (language) => {
    Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
    vi.mocked(getReview).mockResolvedValue(review);
    const payload = {
      kind: "human_step_requested",
      step: "fictional-review-questions@1",
      step_key: "review",
      instructions: "",
      inputs: [
        {
          slot: "change_set",
          from_entry: 3,
          part: null,
          text: "Change set cs-questions",
          value: {
            output_kind: "change_set",
            change_set_id: "cs-questions",
            collection: "project_content",
            head: "h1",
          },
        },
      ],
      response: { kind: "review_output", input: "change_set", comment: "optional" },
    } as unknown as HumanStepRequestedPayload;
    const context = {
      threadId: "fictional-thread",
      overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
      nameOf: () => "Hanna",
    } as unknown as ThreadContextValue;
    const container = document.createElement("div");
    const root = createRoot(container);
    try {
      await i18n.changeLanguage(language);
      await act(async () => {
        root.render(
          withWorkspace(
            createElement(
              MemoryRouter,
              null,
              createElement(
                ThreadContext.Provider,
                { value: context },
                createElement(HumanStepAnswer, { entry: { number: 4 } as ThreadEntry, payload }),
              ),
            ),
          ),
        );
        await Promise.resolve();
      });
      await act(async () => {
        await Promise.resolve();
        await Promise.resolve();
      });
      const text = container.textContent;
      expect(text).toContain(i18n.t("reviews.curation.changes.added"));
      expect(text).toContain(QUESTION);
      expect(text).toContain(EVIDENCE.slice(0, 20));
      expect(text).toContain(i18n.t("reviews.checks.title"));
      expect(text).toContain(FINDING);
      const buttons = [...container.querySelectorAll("button")].map((button) => button.textContent);
      expect(buttons).toContain(i18n.t("threads.humanStep.confirm"));
      // Nothing here changes the change set: consolidating is the curators' review step's.
      expect(buttons).not.toContain(i18n.t("reviews.fold.open"));
      expect(container.querySelector('a[href="/reviews/cs-questions"]')).toBeNull();
    } finally {
      await act(async () => {
        root.unmount();
        await Promise.resolve();
      });
      await i18n.changeLanguage("en");
    }
  },
);

// Spec: Sol round 2 on Demo 1 (P3): with the consolidation report as a second input, both inputs opened folded and
// the questions took a click. The reviewed input opens; the others may stay folded.
it("opens the reviewed change set among the step's inputs, and keeps the report folded", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  vi.mocked(getReview).mockResolvedValue(review);
  const report = { status: "pass", summary: "No question changed.", results: [] };
  const payload = {
    kind: "human_step_requested",
    step: "fictional-review-questions@2",
    step_key: "review",
    instructions: "",
    inputs: [
      {
        slot: "change_set",
        from_entry: 3,
        part: null,
        text: "Change set cs-questions",
        value: { output_kind: "change_set", change_set_id: "cs-questions", collection: "project_content", head: "h1" },
      },
      {
        slot: "report",
        from_entry: 5,
        part: "report",
        text: JSON.stringify(report),
        value: {
          output_kind: "value",
          value_kind: "check_report",
          digest: `sha256-jcs:${"b".repeat(64)}`,
          value: report,
        },
      },
    ],
    response: { kind: "review_output", input: "change_set", comment: "optional" },
  } as unknown as HumanStepRequestedPayload;
  const context = {
    threadId: "fictional-thread",
    overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
    nameOf: () => "Hanna",
  } as unknown as ThreadContextValue;
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage("en");
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(
            MemoryRouter,
            null,
            createElement(
              ThreadContext.Provider,
              { value: context },
              createElement(HumanStepAnswer, { entry: { number: 6 } as ThreadEntry, payload }),
            ),
          ),
        ),
      );
      await Promise.resolve();
    });
    const folds = [...container.querySelectorAll("details")].filter(
      (fold) => fold.parentElement?.closest("details") === null,
    );
    const reviewed = folds.find((fold) => fold.textContent.includes(QUESTION));
    expect(reviewed?.open).toBe(true);
    expect(folds.find((fold) => fold.textContent.includes(report.summary))?.open).toBe(false);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});

// Spec: Sol R1/R2 on this package: the repeat and possible-duplicate flags come in the consolidation tool's report
// (`consolidate-competency-questions.py`, a `check_report` that names no check run), and read as the review's checks
// do, never as raw JSON.
it("reads a consolidation report the step is given as checks with their flags", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const duplicate = `May be duplicated by: ${QUESTION}`;
  const report = {
    status: "pass",
    summary: "possible_duplicate: 1. 1 edits staged; nothing merged.",
    change_set_id: "cs-questions",
    head: "h1",
    results: [
      {
        check_id: "q2@c",
        kind: "competency_question",
        status: "pass",
        title: "Which benefices did a cleric hold?",
        consolidation: "possible_duplicate",
        summary: "A possible duplicate.",
        cannot_run_reason: null,
        finding_count: 1,
        rule_set: null,
        findings: [{ message: duplicate, severity: "warning", focus: "q1@b", rule: "possible_duplicate" }],
      },
    ],
  };
  const payload = {
    kind: "human_step_requested",
    step: "fictional-review-questions@1",
    step_key: "review",
    instructions: "",
    inputs: [
      {
        slot: "report",
        from_entry: 5,
        part: "report",
        text: JSON.stringify(report),
        value: {
          output_kind: "value",
          value_kind: "check_report",
          digest: `sha256-jcs:${"a".repeat(64)}`,
          value: report,
        },
      },
    ],
    response: { kind: "text" },
  } as unknown as HumanStepRequestedPayload;
  const context = {
    threadId: "fictional-thread",
    overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
    nameOf: () => "Hanna",
  } as unknown as ThreadContextValue;
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage("en");
    await act(async () => {
      root.render(
        withWorkspace(
          createElement(
            MemoryRouter,
            null,
            createElement(
              ThreadContext.Provider,
              { value: context },
              createElement(HumanStepAnswer, { entry: { number: 6 } as ThreadEntry, payload }),
            ),
          ),
        ),
      );
      await Promise.resolve();
    });
    // The flag reads with the severity its report gives it (#236).
    const flag = [...container.querySelectorAll("li")].find(
      (item) => item.textContent === `${i18n.t("reviews.checks.severity.warning")}${duplicate}`,
    );
    expect(flag).toBeDefined();
    expect(container.textContent).toContain(report.summary);
    expect(container.querySelector("pre")).toBeNull();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
