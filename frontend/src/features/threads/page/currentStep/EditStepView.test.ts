// @vitest-environment happy-dom
import { act, createElement, useContext } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../../api/threads/liveMessages";
import { answerHumanStep } from "../../../../api/threads/threadsApi";
import { ChangeSetStepContext } from "../../../processAuthoring/draft/changeSetStep";
import { ThreadContext, type ThreadContextValue } from "../threadPageContext";
import EditStepView from "./EditStepView";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: (reference: string) =>
    Promise.resolve({ reference, itemId: "step-1", name: "Fictional step", content: { kind: "step", definition: {} } }),
}));
vi.mock("../../../../api/content/changeSetsApi", () => ({ readChangeSetHead: () => Promise.resolve("head-2") }));
vi.mock("../../../../api/threads/threadsApi", () => ({
  answerHumanStep: vi.fn().mockResolvedValue({}),
  newClientKey: () => "key-1",
}));
vi.mock("../../../changeSets/changeSetChoice", () => ({
  commitToChangeSet: vi.fn().mockResolvedValue({ kind: "proposed", changeSetId: "cs-fictional" }),
}));
vi.mock("../../../processAuthoring/draft/authoringOptions", () => ({
  useAuthoringOptions: () => ({ state: { status: "loaded", value: {} }, reload: vi.fn() }),
}));
vi.mock("../../../workflows/edit/WorkflowEditMode", () => ({ default: () => null }));
vi.mock("../../data/useThreadProcess", () => ({
  useThreadProcess: () => ({ state: { status: "loading" }, reload: vi.fn() }),
}));
vi.mock("../../../processAuthoring/draft/CopyDestination", () => ({ default: () => null }));
// The form saves through AddToChangeSet, through the step it is shown in.
vi.mock("../../../processAuthoring/ItemEditForm", () => ({
  default: function SavingForm() {
    const step = useContext(ChangeSetStepContext);
    return createElement(
      "button",
      {
        type: "button",
        onClick: () => {
          void step.save("fictional-project", { kind: "new", title: "Edit" }, []);
        },
      },
      "save",
    );
  },
}));

/** The step version the edit names: an exact item version (`schema/edited-items/golden.json`). */
const EDITED = "019a1111-0000-7000-8000-000000000001@3333333333333333333333333333333333333333";
const entry = { number: 12 } as ThreadEntry;
const payload = {
  kind: "human_step_requested",
  step_key: "edit",
  instructions: "",
  response: { kind: "propose_change" },
  inputs: [
    {
      slot: "item",
      from_entry: null,
      text: EDITED,
      value: { output_kind: "value", value_kind: "text", value: EDITED },
    },
  ],
} as unknown as HumanStepRequestedPayload;

let container: HTMLDivElement;
let root: Root;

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

it("answers the edit step with the saved change set at its current head (ADR-0031 D2, P3's propose_change rule)", async () => {
  const context = {
    threadId: "thread-1",
    overview: { projectId: "fictional-project", bindings: { content_version: "project@c1" } },
  } as unknown as ThreadContextValue;
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        null,
        createElement(ThreadContext.Provider, { value: context }, createElement(EditStepView, { entry, payload })),
      ),
    );
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("button")?.click();
    await Promise.resolve();
    await Promise.resolve();
  });
  expect(answerHumanStep).toHaveBeenCalledExactlyOnceWith("thread-1", {
    answersEntry: 12,
    comment: null,
    choice: null,
    result: { output_kind: "change_set", change_set_id: "cs-fictional", head: "head-2", collection: "project_content" },
    clientRequestId: "key-1",
  });
});
