// @vitest-environment happy-dom
// Spec: F105, TR-B1b-04 (Terra, 29 Oct). The talk prompt says before sending that the agent
// may revise the reviewed item and the review starts again. (The question and the agent's
// answer at the top of a renewed review are the waiting step's, for every kind of review:
// WaitingStepView.test.ts.) Fictional entries only.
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

function payload(): HumanStepRequestedPayload {
  return {
    kind: "human_step_requested",
    step_key: "review",
    instructions: "",
    response: { kind: "review_output", input: "annotations", talk: "talk-with-the-agent" },
    inputs: [
      {
        slot: "annotations",
        from_entry: 5,
        text: "",
        value: { output_kind: "annotations", document: "doc@v1", label_list: "labels@v1", annotations: [] },
      },
    ],
  } as unknown as HumanStepRequestedPayload;
}

let container: HTMLDivElement;
let root: Root;

async function show(request: HumanStepRequestedPayload): Promise<void> {
  const context = {
    threadId: "thread-1",
    overview: {
      projectId: "fictional-project",
      viewer: { actions: [{ action: "request_reply", target: null, refusal: null }] },
    },
    mayWrite: true,
    nameOf: () => "",
    supersededRequests: new Set(),
  } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(
          ThreadContext.Provider,
          { value: context },
          createElement(HumanStepAnswer, { entry: { number: 7 } as ThreadEntry, payload: request }),
        ),
      ),
    );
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
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

describe("a review that offers a talk (F105, TR-B1b-04)", () => {
  it("says before sending that the agent may revise the annotations and the review starts again", async () => {
    await show(payload());
    const open = [...container.querySelectorAll("button")].find(
      (found) => found.textContent === i18n.t("threads.talk.open"),
    );
    await act(async () => {
      open?.click();
      await Promise.resolve();
    });
    expect(container.textContent).toContain(i18n.t("threads.talk.renews.annotations"));
  });

  // Spec: Bärbel's session, 26 Nov (IM-THREAD): the chosen action, here the talk that corrects, is outlined in red.
  it("outlines the opened talk as the chosen action", async () => {
    await show(payload());
    expect(container.querySelector(".app-chosen-action")).toBeNull();
    const open = [...container.querySelectorAll("button")].find(
      (found) => found.textContent === i18n.t("threads.talk.open"),
    );
    await act(async () => {
      open?.click();
      await Promise.resolve();
    });
    expect(container.querySelector(".app-chosen-action textarea")).not.toBeNull();
  });
});
