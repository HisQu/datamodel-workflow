// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Memory } from "../../../api/threads/memoriesApi";
import i18n from "../../../i18n";
import MemoryWording from "./MemoryWording";

const api = vi.hoisted(() => ({ editMemory: vi.fn() }));
vi.mock("../../../api/threads/memoriesApi", () => ({ editMemory: api.editMemory }));

const fictional: Memory = {
  memoryId: "01a15d66-5dbb-777c-925f-79bdd2ffe997",
  projectId: "fictional-project",
  ownerUserId: "01a15d66-5d7f-7623-9f99-748242d1036c",
  title: "Julian dates",
  note: null,
  reason: null,
  origin: "agent",
  state: "proposed",
  lastUsedAt: null,
  useCount: 0,
  sources: [],
  mayChange: true,
  mayConfirm: false,
  mayDiscard: false,
  keptIn: "01a15d66-5e00-7000-8000-000000000001",
  attachedTo: null,
};

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.clearAllMocks();
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  vi.unstubAllGlobals();
});

/** The same card, mounted once; only who owns its wording changes. */
const renderCard = async (readOnly: boolean) => {
  await act(async () => {
    root.render(
      createElement(MemoryWording, {
        projectId: "fictional-project",
        memory: fictional,
        onChanged: () => undefined,
        readOnly,
      }),
    );
    await Promise.resolve();
  });
};

const button = (label: string): HTMLButtonElement | undefined =>
  [...container.querySelectorAll("button")].find((candidate) => candidate.textContent === label);

const click = async (label: string) => {
  const found = button(label);
  if (found === undefined) throw new Error(`No button ${label}`);
  await act(async () => {
    found.click();
    await Promise.resolve();
  });
};

const typeTitle = async (text: string) => {
  const input = container.querySelector("input");
  if (input === null) throw new Error("No title field");
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, text);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
};

/** A save the test lets land or fail when it chooses. */
const pendingSave = () => {
  const settle: { resolve: () => void; reject: (error: Error) => void } = {
    resolve: () => undefined,
    reject: () => undefined,
  };
  const promise = new Promise<void>((resolve, reject) => {
    Object.assign(settle, { resolve, reject });
  });
  api.editMemory.mockReturnValueOnce(promise);
  return { promise, ...settle };
};

// Spec: memory.md OW-07: while a memory's review step waits, that step words it; the Thread's own card shows it read-only.
describe("a memory card's wording handed to its review step", () => {
  it("closes an open editor, sends nothing, and keeps the unsaved draft in view until discarded", async () => {
    await renderCard(false);
    await click("Edit");
    await typeTitle("Gregorian dates");

    await renderCard(true);
    expect(button("Save the wording")).toBeUndefined();
    expect(container.querySelector("input")).toBeNull();
    expect(container.textContent).toContain("Julian dates");
    expect(container.querySelector("[role=status]")?.textContent).toContain("Gregorian dates");
    expect(api.editMemory).not.toHaveBeenCalled();

    await click("Discard draft");
    expect(container.querySelector("[role=status]")).toBeNull();
    expect(button("Edit")).toBeUndefined();
    // loses nothing when the open editor changed nothing.
    await renderCard(false);
    await click("Edit");

    await renderCard(true);
    expect(container.querySelector("input")).toBeNull();
    expect(container.querySelector("[role=status]")).toBeNull();
  });

  it("shows the read-only wording at once while a save sent before is pending; the landed save retires the draft", async () => {
    const sent = pendingSave();
    await renderCard(false);
    await click("Edit");
    await typeTitle("Gregorian dates");
    await click("Save the wording");

    await renderCard(true);
    expect(container.querySelector("input")).toBeNull();
    expect(container.textContent).toContain("Julian dates");

    await act(async () => {
      sent.resolve();
      await sent.promise;
    });
    expect(container.querySelector("[role=status]")).toBeNull();
    expect(api.editMemory).toHaveBeenCalledTimes(1);
  });

  it("keeps the draft in view when the save sent before fails", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    const sent = pendingSave();
    await renderCard(false);
    await click("Edit");
    await typeTitle("Gregorian dates");
    await click("Save the wording");

    await renderCard(true);
    expect(container.querySelector("input")).toBeNull();
    await act(async () => {
      sent.reject(new Error("fictional failure"));
      await sent.promise.catch(() => undefined);
    });
    expect(container.querySelector("input")).toBeNull();
    expect(container.querySelector("[role=status]")?.textContent).toContain("Gregorian dates");
  });
});
