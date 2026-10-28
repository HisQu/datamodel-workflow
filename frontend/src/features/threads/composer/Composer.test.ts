// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { postMessage } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import Composer from "./Composer";
import type { ComposerFacts } from "./answeringState";

const TOOL = vi.hoisted(() => ({ kind: "tool", reference: "0190c2d4-1c2a-7b1e-9f00-0000000000a1@fictional", name: "expand_abbreviations" }) as const);

vi.mock("../../../api/threads/threadsApi", () => ({ postMessage: vi.fn(() => Promise.resolve()), newClientKey: () => "fictional-key" }));
vi.mock("../page/threadPageContext", () => ({ useThreadContext: () => ({ threadId: "fictional-thread", overview: { projectId: "fictional-project" } }) }));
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
  viewerIsHost: true,
  servesParticipants: false,
  connectorAttached: true,
  connectorOnline: true,
  routeChosen: true,
  openTurnState: undefined,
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
