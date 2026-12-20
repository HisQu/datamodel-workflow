// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { postMessage } from "../../../api/threads/threadsApi";
import i18n from "../../../i18n";
import { sendToChat } from "../../chatReferences/referenceTray";
import Composer from "./Composer";
import type { ComposerFacts } from "./answeringState";

// Spec: CP-11, Q-93, SOT-06a: one short line where the outlook speaks, the reason worded as the LLM choice words it.
describe("a Run whose route the host's connector can't run now", () => {
  it.each([
    ["no_key", "no API key"],
    ["blocked", "key refused or no credit"],
    ["not_logged_in", "not logged in"],
    ["model_unavailable", "this LLM is not offered"],
  ] as const)("says the agent can't answer: %s", async (reason, words) => {
    await act(async () => {
      root.render(
        createElement(Composer, { facts: { ...LIVE_AND_IDLE, routeUnavailableBecause: reason }, onFork: vi.fn() }),
      );
      await Promise.resolve();
    });
    expect(container.textContent).toContain(`The agent can't answer on the PC this Run runs on: ${words}.`);
  });
});

const TOOL = vi.hoisted(
  () =>
    ({
      kind: "tool",
      reference: "0190c2d4-1c2a-7b1e-9f00-0000000000a1@fictional",
      name: "expand_abbreviations",
    }) as const,
);

const KEYS = vi.hoisted(() => ({ made: 0 }));
vi.mock("../../../api/threads/threadsApi", () => ({
  postMessage: vi.fn(() => Promise.resolve()),
  newClientKey: () => `fictional-key-${String(++KEYS.made)}`,
}));
/** The Run as the page has it: module C's viewer decisions, and the fork's way to its preparation where it is opened. */
const PAGE = vi.hoisted(() => {
  const page: { onForkAt: ((entryNumber: number) => void) | null; forkAtLatest: Record<string, unknown> } = {
    onForkAt: () => undefined,
    forkAtLatest: { refusal: null },
  };
  return page;
});
vi.mock("../page/threadPageContext", () => ({
  useThreadContext: () => ({
    threadId: "fictional-thread",
    onForkAt: PAGE.onForkAt,
    overview: {
      projectId: "fictional-project",
      title: "Fictional Thread",
      viewer: {
        actions: [
          { action: "post_message", target: null, refusal: "saved_not_host", concern: "viewer" },
          { action: "fork_at_latest", target: null, ...PAGE.forkAtLatest },
        ],
      },
    },
  }),
}));
vi.mock("./useSuggestionSources", () => ({
  useSuggestionSources: () => ({ catalogue: [TOOL], documents: [], someFailed: false }),
}));
// The library search finds the same tool; Add… is the picker's button.
vi.mock("../../search", async () => {
  const { createElement: element } = await import("react");
  return {
    LibraryPicker: ({ buttonLabel, onPick }: { buttonLabel: string; onPick: (item: typeof TOOL) => void }) =>
      element(
        "button",
        {
          type: "button",
          onClick: () => {
            onPick(TOOL);
          },
        },
        buttonLabel,
      ),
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
  await act(async () => {
    await Promise.resolve();
    root.render(createElement(Composer, { facts: LIVE_AND_IDLE, onFork: vi.fn() }));
  });
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  PAGE.onForkAt = () => undefined;
  PAGE.forkAtLatest = { refusal: null };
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
const button = (label: string) =>
  [...container.querySelectorAll("button")].find((found) => found.textContent === label);
const click = async (label: string) => {
  await act(async () => {
    button(label)?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    await Promise.resolve();
  });
};
const sentMentions = () => vi.mocked(postMessage).mock.calls.at(-1)?.[1].mentions;

describe("references sent to the chat while this Thread takes no messages (TR-B3-01)", () => {
  it("stay in view in the saved Thread's composer, beside its Fork, and can be dropped", async () => {
    const onFork = vi.fn();
    await act(async () => {
      root.render(
        createElement(Composer, {
          facts: {
            ...LIVE_AND_IDLE,
            threadState: "saved",
            posting: { allowed: false, refusal: "saved_not_host", concern: "viewer", remedy: null, source: null },
          },
          onFork,
        }),
      );
      await Promise.resolve();
    });
    await act(async () => {
      sendToChat("fictional-project", {
        reference: "https://example.invalid/fictional#Letter",
        name: "Letter",
        quote: "A written message",
      });
      await Promise.resolve();
    });
    expect(container.textContent).toContain("Letter");
    expect(container.textContent).toContain(i18n.t("chatReferences.withFork"));
    expect(container.textContent).toContain(i18n.t("threads.fork.atLatest"));
    expect(container.querySelector("textarea")).toBeNull();
  });
});

describe("the fork a Run's message box offers where the viewer can't write (the orchestrator's walk 5 on 09cfe156d, fault B)", () => {
  // Spec: one leading Fork on a Run, the header's, and no invitation to a person offered none. The message box offers the
  // fork from module C's decisions as one more way, with the sentence that invites to it, or neither.
  const SAVED: ComposerFacts = {
    ...LIVE_AND_IDLE,
    threadState: "saved",
    posting: { allowed: false, refusal: "saved_not_host", concern: "viewer", remedy: null, source: null },
  };
  const fork = async (): Promise<HTMLButtonElement | undefined> => {
    await act(async () => {
      root.render(createElement(Composer, { facts: SAVED, onFork: vi.fn() }));
      await Promise.resolve();
    });
    return button(i18n.t("threads.fork.atLatest"));
  };
  const remedy = { needs: "release", holders: ["Administrators"], deciders: [], can_request: false };

  const invited = () => container.textContent.includes(i18n.t("threads.composer.cannotWrite.forkToContinue"));

  it("offers it as one more way beside the header's leading Fork, and invites to it", async () => {
    const offered = await fork();
    expect(offered?.className).not.toContain("app-button-primary");
    expect(container.textContent).toContain(i18n.t("threads.composer.cannotWrite.savedNotHost"));
    expect(invited()).toBe(true);
  });

  it("offers none, and invites to none, where a fork at the latest entry needs what the viewer lacks for the Run's process schema", async () => {
    PAGE.forkAtLatest = {
      refusal: "missing_permission",
      concern: "viewer",
      remedy,
      permission_source: "process_schema",
    };
    expect(await fork()).toBeUndefined();
    expect(invited()).toBe(false);
    // offers none, and invites to none, to a viewer without the right to open a fork.
    PAGE.onForkAt = null;
    PAGE.forkAtLatest = { refusal: "missing_permission", concern: "viewer", remedy, permission_source: "action" };
    expect(await fork()).toBeUndefined();
    expect(container.textContent).toContain(i18n.t("threads.composer.cannotWrite.savedNotHost"));
    expect(invited()).toBe(false);
  });
});

describe("text selected in another view and sent to the chat (F96)", () => {
  const ENTRY = "0190c2d4-1c2a-7b1e-9f00-0000000000b2#7";
  const sentText = () => vi.mocked(postMessage).mock.calls.at(-1)?.[1].text;

  it("goes with the next message as its reference and the quoted text, and leaves the chips", async () => {
    await act(async () => {
      sendToChat("fictional-project", {
        reference: "https://example.invalid/fictional#Letter",
        name: "Letter",
        quote: "A written message",
      });
      sendToChat("fictional-project", { reference: ENTRY, name: "Annotate", quote: null });
      await Promise.resolve();
    });
    expect(container.textContent).toContain("Letter");
    await type("Is this the right class?");
    await click(i18n.t("threads.composer.send"));
    expect(sentText()).toBe(
      `Is this the right class?\n\nhttps://example.invalid/fictional#Letter\n> A written message\n\n${ENTRY}`,
    );
    // A Thread entry it points at is a mention, as a typed one is.
    expect(sentMentions()).toEqual([{ kind: "entry", entry: ENTRY }]);
    expect(container.textContent).not.toContain("Letter");
    // can be dropped before sending.
    {
      await act(async () => {
        sendToChat("fictional-project", {
          reference: "https://example.invalid/fictional#Letter",
          name: "Letter",
          quote: null,
        });
        await Promise.resolve();
      });
      const remove = container.querySelector(`[aria-label="${i18n.t("chatReferences.remove", { name: "Letter" })}"]`);
      await act(async () => {
        remove?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        await Promise.resolve();
      });
      expect(container.textContent).not.toContain("Letter");
      await type("Hello");
      await click(i18n.t("threads.composer.send"));
      expect(sentText()).toBe("Hello");
    }
  });

  // Spec: Bärbel's session, 26 Nov (IM-THREAD): the chat window says it asks, not corrects, and the chosen action is
  // outlined in red so it is easy to see.
  it("says the message is a question about what was sent, outlined as the chosen action until it is sent", async () => {
    const box = () => container.firstElementChild;
    expect(box()?.classList.contains("app-chosen-action")).toBe(false);
    await act(async () => {
      sendToChat("fictional-project", {
        reference: "https://example.invalid/fictional#Letter",
        name: "Letter",
        quote: null,
      });
      await Promise.resolve();
    });
    expect(container.textContent).toContain(i18n.t("chatReferences.chips"));
    expect(box()?.classList.contains("app-chosen-action")).toBe(true);
    await type("Is this the right class?");
    await click(i18n.t("threads.composer.send"));
    expect(box()?.classList.contains("app-chosen-action")).toBe(false);
  });
});

describe("the key a sent message carries, so a retry is recognised (T-6)", () => {
  const sentKey = () => vi.mocked(postMessage).mock.calls.at(-1)?.[1].clientMessageId;
  const failOnce = () => {
    vi.mocked(postMessage).mockRejectedValueOnce(new Error("fictional lost answer"));
  };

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
      sendToChat("fictional-project", {
        reference: "https://example.invalid/fictional#Letter",
        name: "Letter",
        quote: null,
      });
      await Promise.resolve();
    });
    failOnce();
    await type("Hello");
    await click(i18n.t("threads.composer.send"));
    const first = sentKey();
    const remove = container.querySelector(`[aria-label="${i18n.t("chatReferences.remove", { name: "Letter" })}"]`);
    await act(async () => {
      remove?.dispatchEvent(new MouseEvent("click", { bubbles: true }));
      await Promise.resolve();
    });
    await click(i18n.t("threads.composer.send"));
    expect(sentKey()).not.toBe(first);
  });
});

describe("a tool picked into the message (W2-6)", () => {
  it("is given to the agent when `@` inserts it", async () => {
    await type("Expand this with @expand");
    await act(async () => {
      textArea().dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
      await Promise.resolve();
    });
    expect(textArea().value).toBe(`Expand this with ${TOOL.reference} `);
    await click(i18n.t("threads.composer.send"));
    expect(sentMentions()).toEqual([{ kind: "tool", tool: TOOL.reference }]);
    // is given to the agent the same way when Add… inserts it.
    await type("Expand this with ");
    await click(i18n.t("threads.composer.add"));
    expect(textArea().value).toContain(TOOL.reference);
    await click(i18n.t("threads.composer.send"));
    expect(sentMentions()).toEqual([{ kind: "tool", tool: TOOL.reference }]);
  });
});
