// @vitest-environment happy-dom
import { act, createElement, type ReactElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type {
  OutcomeNoticePayload,
  ThreadStartedPayload,
  WorkflowEventPayload,
} from "../../../api/threads/liveMessages";
import type { ThreadOverview } from "../../../api/threads/threadDecoders";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { OutcomeNoticeBody, ThreadStartedBody, WorkflowEventBody } from "./LogEventEntries";

// Spec: decisions-frontend.md P-F and F126. The log names a Workflow, never its version
// reference, also the one a switch left.

// A tab outside every project: a link's address is its route.
vi.mock("../../../shell/workspace/useWorkspace", () => ({
  useWorkspace: () => ({ open: vi.fn(), addressOf: (route: string) => route }),
}));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: object) => (values === undefined ? key : `${key} ${JSON.stringify(values)}`),
  }),
}));

const LEFT = "workflow:fictional-draft@1";
const FOLLOWED = "workflow:fictional-summary@1";
const NAMES = new Map([
  [LEFT, "Draft and check notes"],
  [FOLLOWED, "Summarise notes for readers"],
]);
const context = {
  overview: { workflow: FOLLOWED, departures: [{ workflow: LEFT, afterStep: "check" }] } as unknown as ThreadOverview,
  workflowName: "Summarise notes for readers",
  workflowNameOf: (reference: string) => NAMES.get(reference) ?? null,
  stepName: (stepKey: string) => stepKey,
  stepNameIn: (workflow: string, stepKey: string) =>
    workflow === LEFT && stepKey === "check" ? "Check the notes" : null,
  currentUserId: "u-ada",
  nameOf: (userId: string) => (userId === "u-ada" ? "Sie" : "Konrad Fictional"),
  changeSetReviewAt: () => null,
  changeSetOutputAt: () => null,
} as unknown as ThreadContextValue;

let container: HTMLDivElement;
let root: Root;

async function show(element: ReactElement): Promise<string> {
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: context }, element));
    await Promise.resolve();
  });
  return container.textContent;
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  vi.unstubAllGlobals();
});

it("names the Workflow a Thread started with after it switched to another, not its reference", async () => {
  const text = await show(
    createElement(ThreadStartedBody, {
      payload: { title: "Letters", workflow: LEFT } as unknown as ThreadStartedPayload,
    }),
  );
  expect(text).toContain("Draft and check notes");
  expect(text).not.toContain(LEFT);
});

it("says the switch from one Workflow to the other after the step it left, by their names", async () => {
  const payload = {
    event: "started",
    workflow: FOLLOWED,
    from_workflow: LEFT,
    after_step: "check",
    step_key: null,
  } as unknown as WorkflowEventPayload;
  const text = await show(createElement(WorkflowEventBody, { payload, byRunner: false }));
  expect(text).toContain("threads.events.workflow.switched");
  expect(text).toContain("Check the notes");
  expect(text).toContain("Draft and check notes");
  expect(text).toContain("Summarise notes for readers");
  expect(text).not.toContain(LEFT);
});

// Spec: F155, as the log's host and settings lines; the orchestrator's image check, 1 Dec (#242 walk): the viewer's own
// merge reads "Sie haben … übernommen" / "You merged …", never "Sie hat …" from the viewer's member name.
it("says the viewer's own change set decision in the you words, another person's by name", async () => {
  // A scrap: a merge's line also loads what the merge made (MergedChangeSet).
  const payload = (by: string) => ({ change_set_id: "cs", outcome: "scrap", by }) as unknown as OutcomeNoticePayload;
  expect(await show(createElement(OutcomeNoticeBody, { payload: payload("u-ada") }))).toBe(
    'threads.events.outcome.scrap {"by":"Sie","context":"you"}',
  );
  expect(await show(createElement(OutcomeNoticeBody, { payload: payload("u-konrad") }))).toBe(
    'threads.events.outcome.scrap {"by":"Konrad Fictional"}',
  );
});

// Spec: an import's merge in its Run (Johannes, 14 Dec: "did not lead to ready to use documents"): the merge line says the
// corpus has a new version, and looks up no model review, which a corpus change set has none of.
it("says a merged corpus import made the corpus's new version", async () => {
  const merged = {
    ...context,
    changeSetOutputAt: () => ({ entry: 4, head: "h", collection: "corpus" }),
  } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(
      createElement(
        ThreadContext.Provider,
        { value: merged },
        createElement(OutcomeNoticeBody, {
          payload: { change_set_id: "cs", outcome: "merge", by: "u-ada" } as unknown as OutcomeNoticePayload,
        }),
      ),
    );
    await Promise.resolve();
  });
  expect(container.textContent).toContain("threads.events.corpusMerged");
  expect(container.querySelector("a[href*='/import-proposals/cs']")?.textContent).toBe(
    "threads.events.corpusMergedOpen",
  );
});
