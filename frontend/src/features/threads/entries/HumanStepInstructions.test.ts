// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepRequestedBody, HumanStepAnswer, HumanInputBody } from "./HumanStepEntries";

it("shows German choices while keeping their stable response keys", async () => {
  // Spec: T-1c: choice labels come from the pinned step, as its request recorded them
  // (W-22, T-1b: no item is read per entry); recorded choices stay source.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const payload = {
    kind: "human_step_requested",
    step: "fictional-step@1234",
    instructions: "",
    inputs: [],
    translations: { de: { choice_labels: { done: "Fertig" } } },
    response: { kind: "choice", options: [{ key: "done", label: "Done" }] },
  } as unknown as HumanStepRequestedPayload;
  const context = {
    threadId: "fictional-thread",
    overview: { viewer: { actions: [] }, projection: {} },
    nameOf: () => "Hanna",
  } as unknown as ThreadContextValue;
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage("de");
    await act(async () => {
      root.render(
        createElement(
          ThreadContext.Provider,
          { value: context },
          createElement(HumanStepAnswer, { entry: { number: 1 } as ThreadEntry, payload }),
        ),
      );
      await Promise.resolve();
    });
    expect(container.textContent).toContain("Fertig");
    expect(container.textContent).not.toContain("Done");
    expect(payload.response).toEqual({ kind: "choice", options: [{ key: "done", label: "Done" }] });
    // Spec: T1C-R1-05: the answered entry uses the same pinned label and keeps the key.
    await act(async () => {
      root.render(
        createElement(HumanInputBody, {
          payload: { kind: "human_input", answers_entry: 1, comment: null, choice: "done", result: null },
          request: payload,
        }),
      );
      await Promise.resolve();
    });
    expect(container.textContent).toContain("Fertig");
    expect(container.textContent).not.toContain("done");
    // Spec: T1C-R1-05: pagination can load answer #101 without request #100.
    await act(async () => {
      root.render(
        createElement(HumanInputBody, {
          payload: { kind: "human_input", answers_entry: 100, comment: null, choice: "done", result: null },
        }),
      );
      await Promise.resolve();
    });
    // It names the answered entry in words, as every reference to an entry does (Johannes, 4 Nov 16:32).
    expect(container.textContent).toContain("Eintrag 100");
    expect(container.textContent).not.toContain("done");
    expect(fetcher).not.toHaveBeenCalled();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
    await i18n.changeLanguage("en");
  }
});

it("shows the pinned step's instructions in the viewer's language and keeps the frozen source", async () => {
  // Spec: T-1b/IM-THREAD: German UI shows German person-step instructions, as the request
  // recorded them from the pinned item (W-22: no item is read per entry); a language it lacks
  // shows the recorded source.
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const source = "Check the text.";
  const payload = {
    kind: "human_step_requested",
    step: "0192f0e2-aaaa-7000-8000-00000000000a@b10b0001",
    instructions: source,
    inputs: [],
    response: { kind: "text" },
    translations: { de: { instructions: "Prüfen Sie den Text." } },
  } as unknown as HumanStepRequestedPayload;
  const context = {
    overview: { viewer: { actions: [] }, projection: {} },
    nameOf: () => "Hanna",
    supersededRequests: new Set(),
  } as unknown as ThreadContextValue;
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage("de");
    await act(async () => {
      root.render(
        createElement(
          ThreadContext.Provider,
          { value: context },
          createElement(HumanStepRequestedBody, { entry: { number: 1 } as ThreadEntry, payload }),
        ),
      );
      await Promise.resolve();
    });
    expect(container.textContent).toContain("Prüfen Sie den Text.");
    expect(container.textContent).not.toContain(source);
    await act(async () => {
      await i18n.changeLanguage("en");
    });
    expect(container.textContent).toContain(source);
    expect(payload.instructions).toBe(source);
    expect(fetcher).not.toHaveBeenCalled();
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
    await i18n.changeLanguage("en");
  }
});

// Spec: P1 of the F143 lead's run-frame proposal, for Johannes's "my focus is scattered" (F143; IM-THREAD: each fact said
// once). While the current step shows this request, its log entry leaves the instructions to the step, as it already
// leaves its inputs (F104), and keeps only the way to the step.
it("leaves a request's instructions to the current step while that step shows the request", async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const instructions = "Review the fictional change set.";
  const payload = {
    kind: "human_step_requested",
    step: "fictional-step@1234",
    instructions,
    inputs: [],
    response: { kind: "text" },
    translations: null,
  } as unknown as HumanStepRequestedPayload;
  const shown = {
    overview: { viewer: { actions: [] }, projection: {} },
    nameOf: () => "Hanna",
    supersededRequests: new Set(),
    requestInStep: 1,
    currentStep: { current: null },
  } as unknown as ThreadContextValue;
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await act(async () => {
      root.render(
        createElement(
          ThreadContext.Provider,
          { value: shown },
          createElement(HumanStepRequestedBody, { entry: { number: 1 } as ThreadEntry, payload }),
        ),
      );
      await Promise.resolve();
    });
    expect(container.textContent).not.toContain(instructions);
    expect(container.textContent).not.toContain(i18n.t("threads.humanStep.requested"));
    expect(container.querySelector("button")?.textContent).toBe(i18n.t("threads.current.goTo"));

    const answered = { ...shown, requestInStep: null } as unknown as ThreadContextValue;
    await act(async () => {
      root.render(
        createElement(
          ThreadContext.Provider,
          { value: answered },
          createElement(HumanStepRequestedBody, { entry: { number: 1 } as ThreadEntry, payload }),
        ),
      );
      await Promise.resolve();
    });
    expect(container.textContent).toContain(instructions);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
  }
});
