// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../../api/threads/liveMessages";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import WaitingStepView from "./WaitingStepView";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../reviews/page/ReviewWorkspace", () => ({
  default: ({ changeSetId, place }: { changeSetId: string; place: { kind: string; threadId?: string } }) => `review of ${changeSetId} in ${place.kind} ${place.threadId ?? ""}`,
}));
vi.mock("../../entries/HumanStepEntries", () => ({ HumanStepAnswer: () => "answer form", HumanStepInputs: () => "inputs, to read " }));
vi.mock("../../../memories/steps/KeepMemoryStep", () => ({ default: () => "keep form" }));
vi.mock("../../../memories/steps/ReviewMemoryStep", () => ({ default: () => "memory review" }));
vi.mock("./EditStepView", () => ({ default: () => "edit form" }));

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

async function show(payload: HumanStepRequestedPayload, mayAnswer: boolean): Promise<void> {
  const viewer = { actions: [{ action: "answer_request", target: "7", refusal: mayAnswer ? null : "saved_not_host" }] };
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

it("shows a review step as the change set's review in this Thread, also to a curator who may not write (ADR-0031 D4)", async () => {
  await show(request({ kind: "review_change_set", input: "change_set" }, [changeSetInput]), false);
  expect(container.textContent).toBe("review of cs-fictional in step thread-1");
});

it("shows any other person step as its answer form, only to someone who may write; to others its inputs, to read (F104)", async () => {
  await show(request({ kind: "text" }), true);
  expect(container.textContent).toBe("answer form");
  await show(request({ kind: "text" }), false);
  expect(container.textContent).toBe("inputs, to read threads.waits.host");
});

it("shows a memory's review to an approver who may not write, and its keep form only to someone who may (ADR-0031 D5)", async () => {
  await show(request({ kind: "review_memory", input: "memory" }), false);
  expect(container.textContent).toBe("memory review");
  await show(request({ kind: "keep_memory", origin: "origin" }), true);
  expect(container.textContent).toBe("keep form");
  await show(request({ kind: "keep_memory", origin: "origin" }), false);
  expect(container.textContent).toBe("inputs, to read threads.waits.host");
});

