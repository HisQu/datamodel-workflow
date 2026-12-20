// @vitest-environment happy-dom
import { act, createElement, useMemo, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepRequestedBody } from "./HumanStepEntries";

const entry = { number: 7 } as ThreadEntry;
const payload = {
  kind: "human_step_requested",
  step_key: "review",
  instructions: "",
  response: { kind: "text" },
  inputs: [],
} as unknown as HumanStepRequestedPayload;

/** One Thread as its view lays it out: its log's request entry, and its current step below. */
function Thread({ name }: { name: string }) {
  const [section, setSection] = useState<HTMLElement | null>(null);
  const currentStep = useMemo(() => ({ current: section }), [section]);
  const context = {
    threadId: name,
    requestInStep: 7,
    openHumanStepEntry: 7,
    supersededRequests: new Set(),
    overview: { viewer: { actions: [{ action: "answer_request", target: "7", refusal: null }] }, projection: {} },
    nameOf: () => "Hanna",
    currentStep,
  } as unknown as ThreadContextValue;
  return createElement(
    ThreadContext.Provider,
    { value: context },
    createElement("div", { "data-thread": name }, createElement(HumanStepRequestedBody, { entry, payload })),
    // The id every Thread's current step carried before each Thread kept its own (ADR-0039).
    createElement("section", { ref: setSection, id: "thread-current-step", "data-step-of": name }),
  );
}

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => {
    root.render([
      createElement(Thread, { key: "a", name: "thread-a" }),
      createElement(Thread, { key: "b", name: "thread-b" }),
    ]);
    await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
});

describe("bringing the current step into view from the log (OW-08, ADR-0039)", () => {
  it("scrolls the current step of the Thread it is clicked in, with another Thread open beside it", async () => {
    const scrolled = vi.fn();
    for (const section of host.querySelectorAll("section")) {
      section.scrollIntoView = () => {
        scrolled(section.getAttribute("data-step-of"));
      };
    }
    const answer = host.querySelector('[data-thread="thread-b"] button');
    expect(answer?.textContent).toBe(i18n.t("threads.current.answerThere"));
    await act(async () => {
      (answer as HTMLButtonElement).click();
      await Promise.resolve();
    });
    expect(scrolled.mock.calls).toEqual([["thread-b"]]);
  });
});
