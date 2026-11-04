// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ActionRefusal, HumanStepRequestedPayload, ThreadEntry } from "../../../../api/threads/liveMessages";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import WaitingStepView from "./WaitingStepView";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../reviews/page/ReviewWorkspace", () => ({
  default: ({ changeSetId, place }: { changeSetId: string; place: { kind: string; threadId?: string } }) => `review of ${changeSetId} in ${place.kind} ${place.threadId ?? ""}`,
}));
const { humanStepInputs } = vi.hoisted(() => ({
  humanStepInputs: vi.fn((_: { payload: HumanStepRequestedPayload; opened?: (input: HumanStepRequestedPayload["inputs"][number]) => boolean }) => "inputs, to read "),
}));
vi.mock("../../entries/HumanStepEntries", () => ({ HumanStepAnswer: () => "answer form", HumanStepInputs: humanStepInputs }));
vi.mock("../../../memories/steps/KeepMemoryStep", () => ({ default: () => "keep form" }));
vi.mock("../../../memories/steps/ReviewMemoryStep", () => ({ default: () => "memory review" }));
vi.mock("./EditStepView", () => ({ default: () => "edit form" }));
vi.mock("../../talk/TalkWithAgent", () => ({
  default: ({ reviewEntry, reviewed, unavailable }: { reviewEntry: number; reviewed: string | null; unavailable?: string }) =>
    ` talk about ${reviewed ?? "?"} at ${String(reviewEntry)}${unavailable === undefined ? "" : `, not now: ${unavailable}`}`,
}));

const entry = { number: 7 } as ThreadEntry;

function request(response: Record<string, unknown>, inputs: HumanStepRequestedPayload["inputs"] = []): HumanStepRequestedPayload {
  return { kind: "human_step_requested", step_key: "review", instructions: "", response, inputs } as unknown as HumanStepRequestedPayload;
}

const changeSetInput = {
  slot: "change_set",
  from_entry: 5,
  text: "",
  value: { output_kind: "change_set", change_set_id: "cs-fictional", collection: "content" },
} as unknown as HumanStepRequestedPayload["inputs"][number];

let container: HTMLDivElement;
let root: Root;

/** Request 7 waits; module C allows answering it, or refuses with `refusal`, and asking the agent with `replyRefusal`. */
async function show(payload: HumanStepRequestedPayload, refusal: ActionRefusal | null, replyRefusal: ActionRefusal | null = null): Promise<void> {
  const viewer = { actions: [{ action: "answer_request", target: "7", refusal }, { action: "request_reply", target: null, refusal: replyRefusal }] };
  const projection = { open_human_step: { request_entry: 7, step_key: "confirm", response_kind: "text", audience: "host" } };
  const context = { threadId: "thread-1", overview: { projectId: "fictional-project", host: "host-1", viewer, projection }, nameOf: () => "Hanna" } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(createElement(ThreadContext.Provider, { value: context }, createElement(WaitingStepView, { entry, payload })));
    await Promise.resolve();
  });
}

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  vi.unstubAllGlobals();
});

// A review, a result or a memory is answered by its owners, whoever hosts: module C allows it until the Run closes.
it("shows a review step as the change set's review in this Thread, also to a curator who may not write (ADR-0031 D4)", async () => {
  await show(request({ kind: "review_change_set", input: "change_set" }, [changeSetInput]), null);
  expect(container.textContent).toBe("review of cs-fictional in step thread-1");
});

it("shows what a change set was made from before its review, its annotations open, never the change set twice", async () => {
  // Spec: Johannes, 4 Nov 06:51, on the one final review of Demo 1: "for results the annotation view is a must with the
  // spans, similar to the regest viewer". The step's other inputs read with the review: rendered at the end of a review
  // some 20,000 px tall (sandbox, 4 Nov), three folded lines went unseen; so they come first, the annotations open.
  const annotations = { slot: "annotations", from_entry: 3, text: "", value: { output_kind: "annotations", document: "d@v", label_list: "l@v", annotations: [] } } as unknown as HumanStepRequestedPayload["inputs"][number];
  const check = { slot: "annotation_check", from_entry: 4, text: "", value: { output_kind: "value", value_kind: "check_report", value: {} } } as unknown as HumanStepRequestedPayload["inputs"][number];
  await show(request({ kind: "review_change_set", input: "change_set" }, [changeSetInput, annotations, check]), null);
  expect(container.textContent).toBe("inputs, to read review of cs-fictional in step thread-1");
  const shown = humanStepInputs.mock.lastCall?.[0];
  expect(shown?.payload.inputs.map((input) => input.slot)).toEqual(["annotations", "annotation_check"]);
  expect([annotations, check].map((input) => shown?.opened?.(input))).toEqual([true, false]);
});

// E2 (2 Nov): every review of an agent's work offers Talk with the agent; the server decides whether the request offers it.
it("offers Talk with the agent below a change set's review whose request offers it, and says why it isn't the viewer's", async () => {
  await show(request({ kind: "review_change_set", input: "change_set", talk: "talk-step@1" }, [changeSetInput]), null);
  expect(container.textContent).toBe("review of cs-fictional in step thread-1 talk about change_set at 7");
  // A curator who may decide but not run the agent (a saved Run they don't host) sees why the talk isn't theirs.
  await show(request({ kind: "review_change_set", input: "change_set", talk: "talk-step@1" }, [changeSetInput]), null, "saved_not_host");
  expect(container.textContent).toMatch(/^review of cs-fictional in step thread-1 talk about change_set at 7, not now: .+/);
});

// Proposal 0.8, O1, "How E2 is built" (Johannes, 3 Nov): the talk is the common review part's, so a memory review offers it too.
it("offers Talk with the agent below a memory review whose request offers it", async () => {
  const memoryInput = { slot: "memory", from_entry: 5, text: "", value: null } as unknown as HumanStepRequestedPayload["inputs"][number];
  await show(request({ kind: "review_memory", input: "memory", talk: "talk-step@1" }, [memoryInput]), null);
  expect(container.textContent).toBe("memory review talk about ? at 7");
  await show(request({ kind: "review_memory", input: "memory" }, [memoryInput]), null);
  expect(container.textContent).toBe("memory review");
});

it("shows any other person step as its answer form, only to someone who may write; to others its inputs, to read (F104)", async () => {
  await show(request({ kind: "text" }), null);
  expect(container.textContent).toBe("answer form");
  await show(request({ kind: "text" }), "saved_not_host");
  expect(container.textContent).toBe("inputs, to read threads.waits.host");
});

it("shows a memory's review to an approver who may not write, and its keep form only to someone who may (ADR-0031 D5)", async () => {
  await show(request({ kind: "review_memory", input: "memory" }), null);
  expect(container.textContent).toBe("memory review");
  await show(request({ kind: "keep_memory", origin: "origin" }), null);
  expect(container.textContent).toBe("keep form");
  await show(request({ kind: "keep_memory", origin: "origin" }), "saved_not_host");
  expect(container.textContent).toBe("inputs, to read threads.waits.host");
});

it("offers no owner's view of a closed Run's request: it takes no answer, and says why (W-22 slice 2)", async () => {
  await show(request({ kind: "review_memory", input: "memory" }), "closed");
  expect(container.textContent).toBe("inputs, to read refusals.closed");
  await show(request({ kind: "review_change_set", input: "change_set" }, [changeSetInput]), "closed");
  expect(container.textContent).toBe("inputs, to read refusals.closed");
});
