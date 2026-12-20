// @vitest-environment happy-dom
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
  newClientKey: () => "fictional-key",
}));

const entry = { number: 3 } as ThreadEntry;
const request = (response: Record<string, unknown>) =>
  ({
    kind: "human_step_requested",
    step_key: "intent",
    instructions: "Describe the fictional research intent.",
    response,
    inputs: [],
  }) as unknown as HumanStepRequestedPayload;

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

const show = async (payload: HumanStepRequestedPayload) => {
  const context = {
    threadId: "fictional-thread",
    overview: { projectId: "fictional-project", viewer: { actions: [] } },
    nameOf: () => "",
    supersededRequests: new Set(),
  } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepAnswer, { entry, payload })),
      ),
    );
    await Promise.resolve();
  });
};
const type = async (text: string) => {
  const field = container.querySelector("textarea");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, text);
    field?.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
};
const labels = () => [...container.querySelectorAll("label")].map((label) => label.textContent);

// Spec: #209 3.3, IM-THREAD (one meaning per word): the field says what the step's declaration says, typed into or not.
describe("a person step's comment field", () => {
  it("stays required on a free-text step once something is typed", async () => {
    await show(request({ kind: "text" }));
    expect(labels()).toContain(i18n.t("threads.humanStep.commentRequired"));
    await type("A fictional intent");
    expect(labels()).toContain(i18n.t("threads.humanStep.commentRequired"));
    expect(labels()).not.toContain(i18n.t("threads.humanStep.comment"));
    // is optional where the step offers a choice.
    await show(request({ kind: "choice", options: [{ key: "keep", label: "Keep" }] }));
    expect(labels()).toContain(i18n.t("threads.humanStep.comment"));
  });
});
