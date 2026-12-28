// @vitest-environment happy-dom
// Spec: reviews.md R-8: module C names the entries a save takes; the dialog lists those, each with the start module C
// proposes, and saves what is left picked at the entry module C names. It asks once, when it opens. Doubles: the API
// (the offer, with starts no rule here would guess, the name's lookup, the save) and navigation. Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getSaveOffer, saveAsWorkflow } from "../../api/content/workflowSavesApi";
import i18n from "../../i18n";
import SaveAsWorkflowDialog from "./SaveAsWorkflowDialog";

vi.mock("../../api/content/workflowSavesApi", () => ({ getSaveOffer: vi.fn(), saveAsWorkflow: vi.fn() }));
vi.mock("../../api/content/workflowsApi", () => ({ listWorkflows: () => Promise.resolve({ workflows: [] }) }));
vi.mock("react-router", () => ({ useNavigate: () => () => undefined }));

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  await i18n.changeLanguage("en");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  host.remove();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

async function settledAfter(action: () => void) {
  await act(async () => {
    action();
    await Promise.resolve();
    await Promise.resolve();
  });
}

it("lists the entries module C names and saves those left picked, at the entry it names", async () => {
  vi.mocked(getSaveOffer).mockResolvedValue({
    savedAt: 9,
    candidates: [
      { entry: 2, kind: "reply_turn", stepKey: null, preview: "Name the abbey.", defaultStart: "on_request" },
      { entry: 4, kind: "step_turn", stepKey: "annotate", preview: "", defaultStart: "automatic" },
      { entry: 7, kind: "human_step", stepKey: "review", preview: "", defaultStart: "on_request" },
    ],
  });
  vi.mocked(saveAsWorkflow).mockResolvedValue("change-set-1");
  await settledAfter(() => {
    root.render(createElement(SaveAsWorkflowDialog, { projectId: "p", threadId: "t", onClose: () => undefined }));
  });

  const boxes = [...document.body.querySelectorAll<HTMLInputElement>('input[type="checkbox"]')];
  expect(boxes.map((box) => box.closest("li")?.querySelector("span.truncate")?.textContent)).toEqual([
    "entry 2 Name the abbey.",
    "entry 4 annotate",
    "entry 7 review",
  ]);

  const name = document.body.querySelector<HTMLInputElement>("input:not([type])");
  if (name === null) throw new Error("No name field");
  await settledAfter(() => {
    boxes[0]?.click();
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(name, "Fictional marking");
    name.dispatchEvent(new Event("input", { bubbles: true }));
  });
  const save = [...document.body.querySelectorAll("button")].find(
    (button) => button.textContent.trim() === "Propose the process schema",
  );
  await settledAfter(() => save?.click());

  expect(vi.mocked(getSaveOffer)).toHaveBeenCalledTimes(1);
  expect(vi.mocked(saveAsWorkflow)).toHaveBeenCalledWith(
    "t",
    expect.objectContaining({
      savedAt: 9,
      steps: [
        { entry: 4, key: null, start: "automatic" },
        { entry: 7, key: null, start: "on_request" },
      ],
    }),
  );
});
