// @vitest-environment happy-dom
// Spec: F105, TR-B1b-04 (Terra, 29 Oct). A review renewed by a talk shows the person's
// question and the agent's answer at its top, above what it reviews, not up the log; and the
// talk prompt says before sending that the agent may revise the reviewed item and the review
// starts again. Fictional entries only.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

vi.mock("../../../api/threads/threadsApi", () => ({
  answerHumanStep: vi.fn(() => Promise.resolve()),
  talkWithAgent: vi.fn(() => Promise.resolve()),
  newClientKey: () => "fictional-key",
}));
vi.mock("../../annotation/AnnotationSetView", () => ({ default: () => "the reviewed annotations" }));

const QUESTION = "Why is 'absol.' marked as an event?";
const ANSWER = "Because the entry uses it for the absolution; I widened the span to 'm. absol.'.";

function payload(answered: boolean): HumanStepRequestedPayload {
  return {
    kind: "human_step_requested",
    step_key: "review",
    instructions: "",
    response: { kind: "review_output", input: "annotations", talk: "talk-with-the-agent" },
    inputs: [{
      slot: "annotations",
      from_entry: 5,
      text: "",
      value: { output_kind: "annotations", document: "doc@v1", label_list: "labels@v1", annotations: [] },
    }],
    ...(answered ? { answered_talk: { request: QUESTION, answer: ANSWER } } : {}),
  } as unknown as HumanStepRequestedPayload;
}

let container: HTMLDivElement;
let root: Root;

async function show(request: HumanStepRequestedPayload): Promise<void> {
  const context = { threadId: "thread-1", overview: { projectId: "fictional-project" }, mayWrite: true, nameOf: () => "", supersededRequests: new Set() } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepAnswer, { entry: { number: 7 } as ThreadEntry, payload: request }))));
    await Promise.resolve();
  });
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { root.unmount(); await Promise.resolve(); });
  container.remove();
});

describe("a review renewed by a talk (F105, TR-B1b-04)", () => {
  it("shows the question and the agent's answer above what it reviews", async () => {
    await show(payload(true));
    const text = container.textContent;
    expect(text).toContain(QUESTION);
    const answerAt = text.indexOf(ANSWER);
    expect(answerAt).toBeGreaterThanOrEqual(0);
    expect(answerAt).toBeLessThan(text.indexOf("the reviewed annotations"));
  });

  it("shows no answer on a review no talk renewed", async () => {
    await show(payload(false));
    expect(container.textContent).not.toContain(i18n.t("threads.talk.answered"));
  });

  it("says before sending that the agent may revise the annotations and the review starts again", async () => {
    await show(payload(false));
    const open = [...container.querySelectorAll("button")].find((found) => found.textContent === i18n.t("threads.talk.open"));
    await act(async () => { open?.click(); await Promise.resolve(); });
    expect(container.textContent).toContain(i18n.t("threads.talk.renews.annotations"));
  });
});
