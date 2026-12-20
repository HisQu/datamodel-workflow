// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi, type MockInstance } from "vitest";
import { allowing, refused } from "../../api/access/decisionFixtures";
import i18n from "../../i18n";
import type * as ProjectContext from "../../projects/projectContext";
import { useChatDestination, type ChatDestination } from "./referenceTray";
import SelectionToChat, { AskInChatButton, CHAT_SELECTION_OFFERED } from "./SelectionToChat";
import { removeFromChat } from "./referenceTray";

const prepare = vi.hoisted(() => vi.fn());
const open = vi.hoisted(() => vi.fn());
vi.mock("../../shell/workspace", () => ({ useWorkspace: () => ({ open }) }));
// Whether the viewer may start Threads in the chosen project, as its overview serves the decision.
const permits = vi.hoisted(() => ({ start: true, selected: "fictional" }));
vi.mock("../../projects/projectContext", async (importOriginal) => ({
  ...(await importOriginal<typeof ProjectContext>()),
  useProjects: () => ({
    selectedProjectId: permits.selected,
    selectedProject: {
      status: "loaded",
      value: {
        project: { projectId: permits.selected },
        decisions: permits.start ? allowing(["propose_change"]) : new Map([["propose_change", refused()]]),
      },
    },
  }),
}));
vi.mock("../threads/prepare", () => ({
  useThreadPreparation: () => ({ prepare }),
  useHerePath: () => "/documents/fictional@1",
}));

/** A Thread's composer open in this window, as the Thread view mounts it. */
function Composer(destination: ChatDestination) {
  useChatDestination(destination);
  return null;
}

const SET = {
  reference: "0192f0c6-8888-7000-8000-000000000001@a1b2c3d4e5f60718293a4b5c6d7e8f9012345678",
  name: "Annotations",
};
const SEGMENT = {
  reference: "0192f0c6-2222-7000-8000-000000000001@3b18e512dba79e4c8300dd08aeb37f8e728b8dad#subentry.2",
  name: "Subentry 2",
};

let host: HTMLDivElement;
let root: Root;
/** What the chat holds for the project, as the composer reads it (this tab's tray). */
const tray = (): unknown => JSON.parse(sessionStorage.getItem("dmw.chat.references.fictional") ?? "[]");

/** An annotation set holding one segment, as Documents shows them. */
function View() {
  const segment = createElement(SelectionToChat, {
    projectId: "fictional",
    subject: SEGMENT,
    children: createElement("p", null, "Abbot Wido of Sonstwo"),
  });
  return createElement(SelectionToChat, {
    projectId: "fictional",
    subject: SET,
    children: [
      createElement("p", { key: "witnesses" }, "Witnesses: "),
      createElement("div", { key: "segment" }, segment),
    ],
  });
}

/** Select `text` in the shown view and release the pointer, as a mouse drag does. */
async function select(text: string) {
  const walker = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node !== null; node = walker.nextNode()) {
    const at = node.textContent?.indexOf(text) ?? -1;
    if (at < 0) continue;
    const range = document.createRange();
    range.setStart(node, at);
    range.setEnd(node, at + text.length);
    window.getSelection()?.removeAllRanges();
    window.getSelection()?.addRange(range);
    await act(async () => {
      document.dispatchEvent(new PointerEvent("pointerup", { bubbles: true }));
      await new Promise((resolve) => requestAnimationFrame(resolve));
    });
    return;
  }
  throw new Error(`No text ${text}`);
}

async function ask() {
  const button = [...document.querySelectorAll("button")].find(
    (found) => found.textContent === i18n.t("chatReferences.ask"),
  );
  expect(button).toBeTruthy();
  await act(async () => {
    button?.click();
    await Promise.resolve();
  });
}

/** Where the browser draws a selection: happy-dom draws none, so each test places it, in view unless it moves it. */
const drawnAt = (top: number) => ({
  top,
  bottom: top + 20,
  left: 40,
  right: 120,
  width: 80,
  height: 20,
  x: 40,
  y: top,
  toJSON: () => ({}),
});
let selectionAt: MockInstance<() => DOMRect>;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  selectionAt = vi.spyOn(Range.prototype, "getBoundingClientRect").mockReturnValue(drawnAt(300));
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => {
    root.render(createElement(View));
    await Promise.resolve();
  });
});
afterEach(async () => {
  prepare.mockReset();
  open.mockReset();
  permits.start = true;
  permits.selected = "fictional";
  window.getSelection()?.removeAllRanges();
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  sessionStorage.clear();
  selectionAt.mockRestore();
});

/** The view, with `beside` mounted next to it as another work tab shows it. */
async function show(beside: ReturnType<typeof createElement>) {
  await act(async () => {
    root.render([createElement(View, { key: "view" }), createElement("div", { key: "beside" }, beside)]);
    await Promise.resolve();
  });
}

/** The view scrolls: what scrolls is any pane, as the window hears it. */
const scrolled = () =>
  act(async () => {
    window.dispatchEvent(new Event("scroll"));
    await Promise.resolve();
  });

const button = (text: string) => [...document.querySelectorAll("button")].find((found) => found.textContent === text);

describe("selected text sent to the chat (F96)", () => {
  it("goes as the innermost thing it lies in, quoted, with the thing that holds it: a span in a segment goes with its annotation set (PC-6)", async () => {
    await select("Abbot Wido");
    await ask();
    expect(tray()).toEqual([
      { ...SET, quote: null },
      { ...SEGMENT, quote: "Abbot Wido" },
    ]);
  });

  it("goes as the outer thing when the selection lies outside the inner one", async () => {
    await select("Witnesses");
    await ask();
    expect(tray()).toEqual([{ ...SET, quote: "Witnesses" }]);
  });

  it("goes once when the inner thing has the outer one's reference, as a label in its term card (PC-6)", async () => {
    const term = { reference: "https://example.invalid/charters#Charter", name: "Charter" };
    const label = createElement(SelectionToChat, {
      projectId: "fictional",
      subject: term,
      children: createElement("p", null, "Urkunde"),
    });
    await act(async () => {
      root.render(createElement(SelectionToChat, { projectId: "fictional", subject: term, children: label }));
      await Promise.resolve();
    });
    await select("Urkunde");
    await ask();
    expect(tray()).toEqual([{ ...term, quote: "Urkunde" }]);
  });

  it("names the Thread whose composer shows it, when one open beside takes messages (TR-B3-03)", async () => {
    await show(
      createElement(Composer, {
        projectId: "fictional",
        threadId: "thread-1",
        title: "Witnesses of 1187",
        takesMessages: true,
      }),
    );
    await select("Abbot Wido");
    await ask();
    expect(host.ownerDocument.body.textContent).toContain(
      i18n.t("chatReferences.sentTo", { threads: "“Witnesses of 1187”" }),
    );
    expect(button(i18n.t("chatReferences.newThread"))).toBeUndefined();
    // Show follows the shared content preference (Johannes, 5 Nov 17:51).
    await act(async () => {
      button(i18n.t("chatReferences.show"))?.click();
      await Promise.resolve();
    });
    expect(open).toHaveBeenCalledWith("/threads/thread-1", { placement: "content" });
  });

  it("waits, and starts a new Thread beside through the preparation, when no open Thread takes messages (TR-B3-01, TR-B3-03)", async () => {
    // A saved Thread's composer is open, but takes no messages.
    await show(
      createElement(Composer, {
        projectId: "fictional",
        threadId: "thread-1",
        title: "Saved example",
        takesMessages: false,
      }),
    );
    await select("Abbot Wido");
    await ask();
    expect(host.ownerDocument.body.textContent).toContain(i18n.t("chatReferences.waiting"));
    await act(async () => {
      button(i18n.t("chatReferences.newThread"))?.click();
      await Promise.resolve();
    });
    expect(prepare).toHaveBeenCalledWith(
      {
        kind: "run",
        projectId: "fictional",
        returnTo: "/documents/fictional@1",
        workflow: null,
        entries: [],
        corpusVersion: null,
      },
      { placement: "beside" },
    );
    // The reference waits in the chat for the new Thread's composer.
    expect(tray()).toEqual([
      { ...SET, quote: null },
      { ...SEGMENT, quote: "Abbot Wido" },
    ]);
  });

  // Spec (permissions slice 4): Sol F1 kept a reader from starting one; since GS-8 and redesign R3-5 the
  // offer takes the decision, so a reader sees it unavailable, with why (P-B), and it starts nothing.
  it("waits, and shows a reader who may not start a new Thread why, starting nothing (Sol F1, GS-8)", async () => {
    permits.start = false;
    await select("Abbot Wido");
    await ask();
    expect(host.ownerDocument.body.textContent).toContain(i18n.t("chatReferences.waiting"));
    const offer = button(i18n.t("chatReferences.newThread"));
    expect(offer?.getAttribute("aria-disabled")).toBe("true");
    expect(host.ownerDocument.body.textContent).toContain(i18n.t("refusals.missing_permission"));
    await act(async () => {
      offer?.click();
      await Promise.resolve();
    });
    expect(prepare).not.toHaveBeenCalled();
  });

  it("waits without offering a new Thread when the reference's project is not the one whose permissions are known (Sol G1)", async () => {
    // The person may start Threads in the selected project, but the reference is another project's.
    permits.selected = "another";
    await select("Abbot Wido");
    await ask();
    expect(button(i18n.t("chatReferences.newThread"))).toBeUndefined();
  });

  it("offers Ask in chat on the whole thing again once its reference left the chat (Sol D3)", async () => {
    const term = { reference: "https://example.invalid/charters#Charter", name: "Charter" };
    await act(async () => {
      root.render(createElement(AskInChatButton, { projectId: "fictional", subject: term }));
      await Promise.resolve();
    });
    const ask = () => host.querySelector(`[aria-label="${i18n.t("chatReferences.askAbout", { name: "Charter" })}"]`);
    await act(async () => {
      (ask() as HTMLButtonElement).click();
      await Promise.resolve();
    });
    expect(ask()).toBeNull();
    await act(async () => {
      removeFromChat("fictional", { ...term, quote: null });
      await Promise.resolve();
    });
    expect(ask()).not.toBeNull();
  });

  it("tells the view around it once per selection that offers the chat, so a Run can make room for the chat (#255)", async () => {
    const offered = vi.fn();
    host.addEventListener(CHAT_SELECTION_OFFERED, offered);
    await select("Wido");
    expect(offered).toHaveBeenCalledTimes(1);
    await select("Wido");
    expect(offered).toHaveBeenCalledTimes(1);
    await select("Sonstwo");
    expect(offered).toHaveBeenCalledTimes(2);

    // Scrolled, as when the Run makes room for its message box: the toolbar stays with its selection, told once.
    selectionAt.mockReturnValue(drawnAt(260));
    await scrolled();
    expect(button(i18n.t("chatReferences.ask"))).toBeTruthy();
    expect(offered).toHaveBeenCalledTimes(2);
    await ask();
    expect(tray()).toContainEqual(expect.objectContaining({ quote: "Sonstwo" }));
  });

  it("hides Ask while its passage is scrolled out of its pane's view, under the tabs above it, and offers it again when it comes back (#255)", async () => {
    // The view scrolls in a pane that starts 100 px down the window, below the tabs.
    host.style.overflowY = "auto";
    vi.spyOn(host, "getBoundingClientRect").mockReturnValue({ ...drawnAt(100), bottom: 700, height: 600 });
    await select("Wido");
    expect(button(i18n.t("chatReferences.ask"))).toBeTruthy();

    selectionAt.mockReturnValue(drawnAt(60));
    await scrolled();
    expect(document.querySelector("[role=toolbar]")).toBeNull();

    selectionAt.mockReturnValue(drawnAt(300));
    await scrolled();
    await ask();
    expect(tray()).toContainEqual({ ...SEGMENT, quote: "Wido" });
  });
});
