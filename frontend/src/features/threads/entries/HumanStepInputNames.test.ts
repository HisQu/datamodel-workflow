// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import { MemoryRouter } from "react-router";
import i18n from "../../../i18n";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

// Spec: P-F (internal names never reach the screen) and the orchestrator's UI wording brief, item 8 (E2 finding F4):
// the review step read "Input instance_data" and "Confirm the result of instance_data as it is". The input a
// person reviews is named in words, in the viewer's language.
it.each([
  ["en", "Statements"],
  ["de", "Aussagen"],
])("names the reviewed input in words, never by its key (%s)", async (language, words) => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const payload = {
    kind: "human_step_requested",
    step: "fictional-review@1",
    instructions: "",
    inputs: [
      {
        slot: "instance_data",
        from_entry: 3,
        part: null,
        text: "Fictional statements",
        value: {
          output_kind: "instance_data",
          document: "fictional@v",
          documents: [],
          model: "content@c",
          statements: [],
        },
      },
    ],
    response: { kind: "review_output", input: "instance_data" },
  } as unknown as HumanStepRequestedPayload;
  const context = {
    threadId: "fictional-thread",
    overview: { projectId: "fictional-project", viewer: { actions: [] }, projection: {} },
    nameOf: () => "Hanna",
  } as unknown as ThreadContextValue;
  vi.stubGlobal("fetch", vi.fn());
  const container = document.createElement("div");
  const root = createRoot(container);
  try {
    await i18n.changeLanguage(language);
    // The reviewed instance data is drawn on its document's text (F154), read through the session's document reader.
    await act(async () => {
      root.render(
        createElement(
          MemoryRouter,
          null,
          createElement(
            SourceDocumentContext.Provider,
            { value: READ_THROUGH },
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
    expect(container.textContent).not.toContain("instance_data");
    expect(container.textContent).toContain(words);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    vi.unstubAllGlobals();
    await i18n.changeLanguage("en");
  }
});
