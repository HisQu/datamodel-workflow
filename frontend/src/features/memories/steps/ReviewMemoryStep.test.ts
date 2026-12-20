// @vitest-environment happy-dom
// Spec: proposal 0.8, O1, "How E2 is built" (Johannes, 3 Nov): every review shares one comment rule. A memory review that
// asks for a comment shows a field for it and takes no decision without one; one that names no rule keeps today's
// form, with no comment field. Fictional data only.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Memory } from "../../../api/threads/memoriesApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import ReviewMemoryStep from "./ReviewMemoryStep";

const api = vi.hoisted(() => ({ readMemory: vi.fn(), answerHumanStep: vi.fn() }));
vi.mock("../../../api/threads/memoriesApi", () => ({ readMemory: api.readMemory }));
vi.mock("../../../api/threads/threadsApi", () => ({
  answerHumanStep: api.answerHumanStep,
  newClientKey: () => "fictional-key",
}));
vi.mock("./MemoryWording", () => ({ default: () => null }));
vi.mock("../keep/PassageList", () => ({ default: () => null }));

const MEMORY_ID = "01a15d66-5dbb-777c-925f-79bdd2ffe997";
const entry = { number: 7 } as ThreadEntry;
const proposed = { memoryId: MEMORY_ID, title: "Julian dates", sources: [], mayConfirm: true } as unknown as Memory;

function request(comment: string | null): HumanStepRequestedPayload {
  const response: Record<string, string> = { kind: "review_memory", input: "memory" };
  if (comment !== null) response["comment"] = comment;
  return {
    kind: "human_step_requested",
    step_key: "review",
    step: "fictional-step@1111111111111111111111111111111111111111",
    instructions: "Confirm or discard it.",
    inputs: [{ slot: "memory", from_entry: null, part: null, text: MEMORY_ID, value: null }],
    response,
  } as unknown as HumanStepRequestedPayload;
}

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  api.readMemory.mockResolvedValue(proposed);
  api.answerHumanStep.mockResolvedValue(undefined);
  await i18n.changeLanguage("en");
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

async function show(payload: HumanStepRequestedPayload): Promise<void> {
  await act(async () => {
    root.render(
      createElement(ReviewMemoryStep, { threadId: "thread-1", projectId: "fictional-project", entry, payload }),
    );
    await Promise.resolve();
    await Promise.resolve();
  });
}

function button(label: string): HTMLButtonElement {
  const found = [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);
  if (found === undefined) throw new Error(`no button ${label}`);
  return found;
}

function confirmButton(): HTMLButtonElement {
  return button(i18n.t("memories.action.confirm"));
}

function isOff(control: HTMLButtonElement): boolean {
  return control.getAttribute("aria-disabled") === "true" || control.disabled;
}

async function typeComment(text: string): Promise<void> {
  const area = container.querySelector("textarea");
  if (area === null) throw new Error("no comment field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(area, text);
    area.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
}

it.each(["confirm", "discard"] as const)(
  "asks for the comment its review requires, and sends it with %s",
  async (choice) => {
    await show(request("required"));
    expect(container.querySelector("textarea")?.getAttribute("placeholder")).toBe(
      i18n.t("threads.humanStep.commentRequired"),
    );
    const label = i18n.t(`memories.action.${choice}`);
    expect(isOff(button(label))).toBe(true);

    await typeComment("Matches the fictional letters.");
    await act(async () => {
      button(label).click();
      await Promise.resolve();
    });
    expect(api.answerHumanStep).toHaveBeenCalledWith(
      "thread-1",
      expect.objectContaining({ choice, comment: "Matches the fictional letters." }),
    );
  },
);

it("keeps today's form, with no comment field, where the review names no rule", async () => {
  await show(request(null));
  expect(container.querySelector("textarea")).toBeNull();
  await act(async () => {
    confirmButton().click();
    await Promise.resolve();
  });
  expect(api.answerHumanStep).toHaveBeenCalledWith(
    "thread-1",
    expect.objectContaining({ choice: "confirm", comment: null }),
  );
});
