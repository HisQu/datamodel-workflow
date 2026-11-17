// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { postMessage } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import { sendToChat } from "../../chatReferences/referenceTray";
import Composer from "./Composer";
import type { ComposerFacts } from "./answeringState";

const TOOL = vi.hoisted(() => ({ kind: "tool", reference: "0190c2d4-1c2a-7b1e-9f00-0000000000a1@fictional", name: "expand_abbreviations" }) as const);

const KEYS = vi.hoisted(() => ({ made: 0 }));
vi.mock("../../../api/threads/threadsApi", () => ({ postMessage: vi.fn(() => Promise.resolve()), newClientKey: () => `fictional-key-${String(++KEYS.made)}` }));
vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ threadId: "fictional-thread", overview: { projectId: "fictional-project", title: "Fictional Thread" } }) }));
vi.mock("./useSuggestionSources", () => ({ useSuggestionSources: () => ({ catalogue: [TOOL], documents: [], someFailed: false }) }));
// The library search finds the same tool; Add… is the picker's button.
vi.mock("../../search", async () => {
  const { createElement: element } = await import("react");
  return {
    LibraryPicker: ({ buttonLabel, onPick }: { buttonLabel: string; onPick: (item: typeof TOOL) => void }) =>
      element("button", { type: "button", onClick: () => { onPick(TOOL); } }, buttonLabel),
  };
});

const LIVE_AND_IDLE: ComposerFacts = {
  threadState: "live",
  posting: { allowed: true, refusal: null, concern: null, remedy: null, source: null },
  replying: { allowed: true, refusal: null, concern: null, remedy: null, source: null },
  connectorAttached: true,
  connectorOnline: true,
  routeChosen: true,
  routeUnavailableBecause: null,
  turnOpen: false,
  openTurnAwaitsApproval: false,
  openTurnWaitsForSlot: false,
};

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  await act(async () => { await Promise.resolve(); root.render(createElement(Composer, { facts: LIVE_AND_IDLE, onFork: vi.fn() })); });
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  sessionStorage.clear();
  vi.clearAllMocks();
});

const textArea = () => {
  const found = container.querySelector("textarea");
  expect(found).toBeTruthy();
  return found as HTMLTextAreaElement;
};
const type = async (text: string) => {
  const field = textArea();
  await act(async () => {
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, text);
    field.setSelectionRange(text.length, text.length);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    await Promise.resolve();
  });
};
const button = (label: string) => [...container.querySelectorAll("button")].find((found) => found.textContent === label);
const click = async (label: string) => {
  await act(async () => { button(label)?.dispatchEvent(new MouseEvent("click", { bubbles: true })); await Promise.resolve(); });
};
const sentMentions = () => vi.mocked(postMessage).mock.calls.at(-1)?.[1].mentions;

// Spec: CP-11, Q-93, SOT-06a: one short line where the outlook speaks, the reason worded as the LLM choice words it.
describe("a Run whose route the host's connector can't run now", () => {
  it.each([
    ["no_key", "no API key"],
    ["blocked", "key refused or no credit"],
    ["not_logged_in", "not logged in"],
    ["model_unavailable", "this LLM is not offered"],
  ] as const)("says the agent can't answer: %s", async (reason, words) => {
    await act(async () => { root.render(createElement(Composer, { facts: { ...LIVE_AND_IDLE, routeUnavailableBecause: reason }, onFork: vi.fn() })); await Promise.resolve(); });
    expect(container.textContent).toContain(`The agent can't answer on the PC this Run runs on: ${words}.`);
  });
});

describe("references sent to the chat while this Thread takes no messages (TR-B3-01)", () => {
  it("stay in view in the saved Thread's composer, beside its Fork, and can be dropped", async () => {
    const onFork = vi.fn();
    await act(async () => { root.render(createElement(Composer, { facts: { ...LIVE_AND_IDLE, threadState: "saved", posting: { allowed: false, refusal: "saved_not_host", concern: "viewer", remedy: null, source: null } }, onFork })); await Promise.resolve(); });
    await act(async () => {
      sendToChat("fictional-project", { reference: "https://example.invalid/fictional#Letter", name: "Letter", quote: "A written message" });
      await Promise.resolve();
    });
    expect(container.textContent).toContain("Letter");
    expect(container.textContent).toContain(i18n.t("chatReferences.withFork"));
    expect(container.textContent).toContain(i18n.t("threads.fork.atLatest"));
    expect(container.querySelector("textarea")).toBeNull();
  });
});

describe("text selected in another view and sent to the chat (F96)", () => {
  const ENTRY = "0190c2d4-1c2a-7b1e-9f00-0000000000b2#7";
  const sentText = () => vi.mocked(postMessage).mock.calls.at(-1)?.[1].text;

  it("goes with the next message as its reference and the quoted text, and leaves the chips", async () => {
    await act(async () => {
      sendToChat("fictional-project", { reference: "https://example.invalid/fictional#Letter", name: "Letter", quote: "A written message" });
      sendToChat("fictional-project", { reference: ENTRY, name: "Annotate", quote: null });
      await Promise.resolve();
    });
    expect(container.textContent).toContain("Letter");
    await type("Is this the right class?");
    await click(i18n.t("threads.composer.send"));
    expect(sentText()).toBe(`Is this the right class?\n\nhttps://example.invalid/fictional#Letter\n> A written message\n\n${ENTRY}`);
    // A Thread entry it points at is a mention, as a typed one is.
    expect(sentMentions()).toEqual([{ kind: "entry", entry: ENTRY }]);
    expect(container.textContent).not.toContain("Letter");
  });

  it("can be dropped before sending", async () => {
    await act(async () => {
      sendToChat("fictional-project", { reference: "https://example.invalid/fictional#Letter", name: "Letter", quote: null });
      await Promise.resolve();
    });
    const remove = container.querySelector(`[aria-label="${i18n.t("chatReferences.remove", { name: "Letter" })}"]`);
    await act(async () => { remove?.dispatchEvent(new MouseEvent("click", { bubbles: true })); await Promise.resolve(); });
    expect(container.textContent).not.toContain("Letter");
    await type("Hello");
    await click(i18n.t("threads.composer.send"));
    expect(sentText()).toBe("Hello");
  });
});

describe("the key a sent message carries, so a retry is recognised (T-6)", () => {
  const sentKey = () => vi.mocked(postMessage).mock.calls.at(-1)?.[1].clientMessageId;
  const failOnce = () => { vi.mocked(postMessage).mockRejectedValueOnce(new Error("fictional lost answer")); };

  it("stays the same when the same message is sent again after a failure", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    failOnce();
    await type("Hello");
    await click(i18n.t("threads.composer.send"));
    const first = sentKey();
    await click(i18n.t("threads.composer.send"));
    expect(sentKey()).toBe(first);
  });

  it("changes when a chip is removed after a failure, since that is another message (Sol S3)", async () => {
    vi.spyOn(console, "error").mockImplementation(() => undefined);
    await act(async () => {
      sendToChat("fictional-project", { reference: "https://example.invalid/fictional#Letter", name: "Letter", quote: null });
      await Promise.resolve();
    });
    failOnce();
    await type("Hello");
    await click(i18n.t("threads.composer.send"));
    const first = sentKey();
    const remove = container.querySelector(`[aria-label="${i18n.t("chatReferences.remove", { name: "Letter" })}"]`);
    await act(async () => { remove?.dispatchEvent(new MouseEvent("click", { bubbles: true })); await Promise.resolve(); });
    await click(i18n.t("threads.composer.send"));
    expect(sentKey()).not.toBe(first);
  });
});

describe("a tool picked into the message (W2-6)", () => {
  it("is given to the agent when `@` inserts it", async () => {
    await type("Expand this with @expand");
    await act(async () => { textArea().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); await Promise.resolve(); });
    expect(textArea().value).toBe(`Expand this with ${TOOL.reference} `);
    await click(i18n.t("threads.composer.send"));
    expect(sentMentions()).toEqual([{ kind: "tool", tool: TOOL.reference }]);
  });

  it("is given to the agent the same way when Add… inserts it", async () => {
    await type("Expand this with ");
    await click(i18n.t("threads.composer.add"));
    expect(textArea().value).toContain(TOOL.reference);
    await click(i18n.t("threads.composer.send"));
    expect(sentMentions()).toEqual([{ kind: "tool", tool: TOOL.reference }]);
  });
});
