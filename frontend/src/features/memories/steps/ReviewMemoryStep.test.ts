// @vitest-environment happy-dom
// Spec: proposal 0.8, O1, "How E2 is built" (Johannes, 3 Nov): every review shares one comment rule. A memory review that
// asks for a comment shows a field for it and takes no decision without one; one that names no rule keeps today's
// form, with no comment field. Confirm needs every passage, Discard none (memory.md MEM-5). Fictional data only.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Memory } from "../../../api/threads/memoriesApi";
import type { HumanStepRequestedPayload, ThreadEntry } from "../../../api/threads/liveMessages";
import i18n from "../../../i18n";
import { UiErrorException } from "../../../errors/uiError";
import { notifyMemoriesChanged, onMemoriesChanged } from "../memoryEvents";
import ReviewMemoryStep from "./ReviewMemoryStep";

const api = vi.hoisted(() => ({ readMemory: vi.fn(), answerHumanStep: vi.fn() }));
vi.mock("../../../api/threads/memoriesApi", () => ({ readMemory: api.readMemory }));
vi.mock("../../../api/threads/threadsApi", () => ({
  answerHumanStep: api.answerHumanStep,
  newClientKey: () => "fictional-key",
}));

const MEMORY_ID = "01a15d66-5dbb-777c-925f-79bdd2ffe997";
const entry = { number: 7 } as ThreadEntry;
const QUOTE = "The fictional letters follow the Julian calendar.";
const readable = { entry: "run-1#2", passage: { threadTitle: "Fictional letters", text: QUOTE } };
const missing = { entry: "run-2#5", passage: null };
const proposed = {
  memoryId: MEMORY_ID,
  title: "Julian dates",
  note: null,
  sources: [readable, readable],
  mayChange: true,
  mayConfirm: true,
  mayDiscard: true,
} as unknown as Memory;
/** Two of its three passages, both of one entry, are not available: Discard is left. */
const partly: Memory = { ...proposed, sources: [missing, readable, missing], mayConfirm: false };
const REASON = "You can confirm only when all passages are available.";
const refused = (code: string, details: Record<string, unknown>, status = 422) =>
  new UiErrorException({
    kind: "problem",
    problem: { type: "", title: "", status, detail: "", instance: "", code, requestId: "", details },
  });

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

const UNREACHABLE = refused("dependency_unavailable", {}, 503);

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  api.readMemory.mockResolvedValue(proposed);
  api.answerHumanStep.mockResolvedValue(undefined);
  await i18n.changeLanguage("en");
  container = document.body.appendChild(document.createElement("div"));
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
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

const settle = (action: () => void) =>
  act(async () => {
    action();
    for (let round = 0; round < 6; round++) await Promise.resolve();
  });
const labels = () => [...container.querySelectorAll("button")].map((control) => control.textContent);
const lines = (text: string) => [...container.querySelectorAll("li, p")].filter((line) => line.textContent === text);
const press = (control: HTMLButtonElement) =>
  settle(() => {
    control.focus();
    control.click();
  });
/** The person's work in the step: a comment, and new wording not saved yet. */
async function typeDrafts(): Promise<void> {
  await typeComment("Matches the fictional letters.");
  await press(button("Edit"));
  const title = container.querySelector("input");
  await settle(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(title, "Dates in letters");
    title?.dispatchEvent(new Event("input", { bubbles: true }));
  });
}
const drafts = () =>
  [...container.querySelectorAll<HTMLInputElement>("input, textarea[placeholder]")].map((f) => f.value);
const DRAFTS = ["Dates in letters", "Matches the fictional letters."];

it("shows each missing passage as a plain line, says once why Confirm is absent, and takes a Discard", async () => {
  api.readMemory.mockResolvedValue(partly);
  await show(request("required"));
  expect([...container.querySelectorAll("ul > li")].map((row) => row.querySelector("blockquote")?.textContent)).toEqual(
    [undefined, QUOTE, undefined],
  );
  expect(lines("Passage unavailable")).toHaveLength(2);
  expect(lines(REASON)).toHaveLength(1);
  expect(labels()).toEqual(["Edit", "Discard"]);

  await typeComment("No longer needed.");
  await press(button("Discard"));
  expect(api.answerHumanStep).toHaveBeenCalledWith(
    "thread-1",
    expect.objectContaining({ choice: "discard", comment: "No longer needed." }),
  );
});

it("leaves the decision to the memory's owner where the reader has neither right", async () => {
  api.readMemory.mockResolvedValue({ ...proposed, mayChange: false, mayConfirm: false, mayDiscard: false });
  await show(request("required"));
  expect(lines("Only the person this memory belongs to can confirm or discard it.")).toHaveLength(1);
  expect(labels()).toEqual([]);
  expect(lines(REASON)).toHaveLength(0);
});

describe("a Confirm refused for a missing passage", () => {
  beforeEach(async () => {
    api.answerHumanStep.mockRejectedValue(refused("invalid_value", { reason: "passages_unavailable" }));
    await show(request("required"));
    await typeDrafts();
  });

  it("reads passages and actions again once, keeps the drafts, and keeps focus in the step", async () => {
    api.readMemory.mockResolvedValue(partly);
    const cards = vi.fn();
    const stop = onMemoriesChanged(cards);
    await press(confirmButton());
    stop();
    // The step's own matter: nothing about the memory changed, so no list of cards reads again.
    expect(cards).not.toHaveBeenCalled();
    expect(api.readMemory).toHaveBeenCalledTimes(2);
    expect(lines("Passage unavailable")).toHaveLength(2);
    expect(labels()).toEqual(["Save the wording", "Cancel", "Discard"]);
    expect(lines(REASON)).toHaveLength(1);
    expect(container.querySelector("[role=alert]")).toBeNull();
    expect(drafts()).toEqual(DRAFTS);
    const step = document.activeElement;
    expect(step).toBe(container.firstElementChild);
    expect(step?.getAttribute("aria-label")).toBe("Julian dates");
    expect(document.getElementById(step?.getAttribute("aria-describedby") ?? "")?.textContent).toBe(REASON);
  });

  it("never fetches back a person who went on elsewhere", async () => {
    let answer: (memory: Memory) => void = () => undefined;
    api.readMemory.mockReturnValue(new Promise<Memory>((resolve) => (answer = resolve)));
    await press(confirmButton());
    const elsewhere = document.body.appendChild(document.createElement("button"));
    elsewhere.focus();
    await settle(() => {
      answer(partly);
    });
    expect(labels()).not.toContain("Confirm");
    expect(document.activeElement).toBe(elsewhere);
    elsewhere.remove();
  });

  it("keeps the memory and the drafts when the new read fails, and offers its retry before any Confirm", async () => {
    api.readMemory.mockRejectedValue(UNREACHABLE);
    await press(confirmButton());
    expect(drafts()).toEqual(DRAFTS);
    expect(isOff(confirmButton())).toBe(true);
    expect(isOff(button("Discard"))).toBe(false);
    expect(labels().filter((label) => label === "Try again")).toHaveLength(1);
    expect(api.readMemory).toHaveBeenCalledTimes(2);

    api.readMemory.mockResolvedValue(proposed);
    await press(button("Try again"));
    expect(drafts()).toEqual(DRAFTS);
    expect(isOff(confirmButton())).toBe(false);
    expect(container.querySelector("[role=alert]")).toBeNull();
  });

  it("ignores a late answer to a read asked before the refusal", async () => {
    let refuse: (error: Error) => void = () => undefined;
    api.answerHumanStep.mockReturnValue(new Promise((_resolve, reject) => (refuse = reject)));
    await press(confirmButton());
    let late: (memory: Memory) => void = () => undefined;
    api.readMemory.mockReturnValueOnce(new Promise<Memory>((resolve) => (late = resolve)));
    await settle(notifyMemoriesChanged);
    api.readMemory.mockResolvedValue(partly);
    await settle(() => {
      refuse(refused("invalid_value", { reason: "passages_unavailable" }));
    });
    await settle(() => {
      late(proposed);
    });
    expect(labels()).not.toContain("Confirm");
    expect(lines("Passage unavailable")).toHaveLength(2);
  });
});

// Its wording may have changed in another tab: Confirm takes what the person has seen.
it("offers no Confirm on wording it could not read again, and offers it on the new wording", async () => {
  await show(request(null));
  api.readMemory.mockRejectedValue(UNREACHABLE);
  await settle(notifyMemoriesChanged);
  expect(container.textContent).toContain("Julian dates");
  expect(isOff(confirmButton())).toBe(true);
  api.readMemory.mockResolvedValue({ ...proposed, title: "Gregorian dates" });
  await press(button("Try again"));
  expect(container.textContent).toContain("Gregorian dates");
  expect(isOff(confirmButton())).toBe(false);
});

it("reads nothing again after another refusal, which stays in view", async () => {
  api.answerHumanStep.mockRejectedValue(refused("invalid_value", { reason: "scope" }));
  await show(request(null));
  await press(confirmButton());
  expect(api.readMemory).toHaveBeenCalledTimes(1);
  expect(container.querySelector("[role=alert]")).not.toBeNull();
  expect(isOff(confirmButton())).toBe(false);
});
