// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { expect, it } from "vitest";
import type { HumanStepRequestedPayload } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { READ_THROUGH, SourceDocumentContext } from "../../sources";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepInputs } from "./HumanStepEntries";

// Spec: the orchestrator, 4 Nov 14:10: on German pages the Run view named a person step's inputs by their slot keys,
// spaced ("Annotation check"), not by the step's declared labels ("Prüfung der Annotationen"), which the Workflow
// graph shows. The request records the authored label and its translations (W-22 T-1b); the reader sees theirs, on
// the input's heading and on its text's accessible name alike (Sol high r1).
it.each([
  ["de", "Prüfung der Annotationen"],
  ["en", "Check of the annotations"],
])("names a person step's input by its declared label in the reader's language (%s)", async (language, label) => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  const payload = {
    kind: "human_step_requested",
    step_key: "check",
    step: "fictional-check@1",
    instructions: "Check what the check found.",
    translations: { de: { input_labels: { annotation_check: "Prüfung der Annotationen" } } },
    inputs: [
      {
        slot: "annotation_check",
        from_entry: null,
        part: null,
        text: "Two fictional marks hold.",
        value: null,
        label: "Check of the annotations",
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
    await i18n.changeLanguage(language);
    await act(async () => {
      root.render(
        createElement(
          MemoryRouter,
          null,
          createElement(
            SourceDocumentContext.Provider,
            { value: READ_THROUGH },
            createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepInputs, { payload })),
          ),
        ),
      );
      await Promise.resolve();
    });
    expect(container.querySelector("summary")?.textContent).toBe(label);
    expect(container.querySelector("pre")?.getAttribute("aria-label")).toBe(label);
  } finally {
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    await i18n.changeLanguage("en");
  }
});
