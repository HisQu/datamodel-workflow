// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { DraftGuardContext, type DirtyEditor } from "../../processAuthoring/draft/draftGuardContext";
import type { AnnotationSetEditor } from "../../annotation/useAnnotationSetEditing";
import { ThreadContext, type ThreadContextValue } from "../page/threadPageContext";
import { HumanStepAnswer } from "./HumanStepEntries";

vi.mock("../../../api/threads/threadsApi", () => ({
  answerHumanStep: vi.fn(() => Promise.resolve()),
  talkWithAgent: vi.fn(() => Promise.resolve()),
  newClientKey: () => "fictional-key",
}));
// The span view stands in with one edit: removing the first span.
vi.mock("../../annotation/AnnotationSetView", async () => {
  const { createElement: element } = await import("react");
  return {
    default: ({ editing }: { editing?: AnnotationSetEditor }) =>
      editing === undefined
        ? null
        : element(
            "button",
            {
              type: "button",
              onClick: () => {
                editing.remove("0");
              },
            },
            "remove the first span",
          ),
  };
});

const reviewed = {
  output_kind: "annotations",
  document: "doc@v1",
  label_list: "labels@v1",
  annotations: [{ segment: "doc@v1#head", start: 0, end: 4, quote: "Wido", label: "person", note: "" }],
};
const payload = {
  kind: "human_step_requested",
  step_key: "review",
  instructions: "",
  response: { kind: "review_output", input: "annotations", talk: "talk-with-the-agent" },
  inputs: [{ slot: "annotations", from_entry: 5, text: "", value: reviewed }],
} as unknown as HumanStepRequestedPayload;
const entry = { number: 7 } as ThreadEntry;

let container: HTMLDivElement;
let root: Root;
const editors = new Map<string, DirtyEditor>();
const dirty = () => [...editors.values()].some((editor) => editor.dirty);

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  editors.clear();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  const guard = {
    register: (id: string, editor: DirtyEditor) => {
      editors.set(id, editor);
      return () => {
        editors.delete(id);
      };
    },
    requestClose: (close: () => void) => {
      close();
    },
  };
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
          DraftGuardContext.Provider,
          { value: guard },
          createElement(ThreadContext.Provider, { value: context }, createElement(HumanStepAnswer, { entry, payload })),
        ),
      ),
    );
    await Promise.resolve();
  });
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

const button = (text: string) => [...container.querySelectorAll("button")].find((found) => found.textContent === text);
const press = async (text: string) => {
  expect(button(text)).toBeTruthy();
  await act(async () => {
    button(text)?.click();
    await Promise.resolve();
  });
};

describe("a review's annotation edits and leaving the page (F96, F105)", () => {
  it("no longer hold the page once Talk with the agent has sent them", async () => {
    await press("remove the first span");
    expect(dirty()).toBe(true);
    await press(i18n.t("threads.talk.open"));
    await act(async () => {
      const request = [...container.querySelectorAll("textarea")].at(-1);
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(
        request,
        "Keep the abbot's see out of the span.",
      );
      request?.dispatchEvent(new Event("input", { bubbles: true }));
      await Promise.resolve();
    });
    await press(i18n.t("threads.talk.send"));
    expect(dirty()).toBe(false);
  });
});
