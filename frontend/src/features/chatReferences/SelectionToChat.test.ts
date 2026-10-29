// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../i18n";
import SelectionToChat from "./SelectionToChat";

const SPLIT = vi.hoisted(() => ({ isOpen: true }));
vi.mock("../../shell/workspace", () => ({ useWorkspace: () => ({ split: { isOpen: SPLIT.isOpen, open: vi.fn() } }) }));

const SET = { reference: "0192f0c6-8888-7000-8000-000000000001@a1b2c3d4e5f60718293a4b5c6d7e8f9012345678", name: "Annotations" };
const SEGMENT = { reference: "0192f0c6-2222-7000-8000-000000000001@3b18e512dba79e4c8300dd08aeb37f8e728b8dad#subentry.2", name: "Subentry 2" };

let host: HTMLDivElement;
let root: Root;
/** What the chat holds for the project, as the composer reads it (this tab's tray). */
const tray = (): unknown => JSON.parse(sessionStorage.getItem("dmw.chat.references.fictional") ?? "[]");

/** An annotation set holding one segment, as Documents shows them. */
function View() {
  const segment = createElement(SelectionToChat, { projectId: "fictional", subject: SEGMENT, children: createElement("p", null, "Abbot Wido of Sonstwo") });
  return createElement(SelectionToChat, {
    projectId: "fictional",
    subject: SET,
    children: [createElement("p", { key: "witnesses" }, "Witnesses: "), createElement("div", { key: "segment" }, segment)],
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
  const button = [...document.querySelectorAll("button")].find((found) => found.textContent === i18n.t("chatReferences.ask"));
  expect(button).toBeTruthy();
  await act(async () => { button?.click(); await Promise.resolve(); });
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => { root.render(createElement(View)); await Promise.resolve(); });
});
afterEach(async () => {
  SPLIT.isOpen = true;
  window.getSelection()?.removeAllRanges();
  await act(async () => { root.unmount(); await Promise.resolve(); });
  host.remove();
  sessionStorage.clear();
});

describe("selected text sent to the chat (F96)", () => {
  it("goes as the innermost thing it lies in, quoted, with the thing that holds it: a span in a segment goes with its annotation set (PC-6)", async () => {
    await select("Abbot Wido");
    await ask();
    expect(tray()).toEqual([{ ...SET, quote: null }, { ...SEGMENT, quote: "Abbot Wido" }]);
  });

  it("goes once when the inner thing has the outer one's reference, as a label in its term card (PC-6)", async () => {
    const term = { reference: "https://example.invalid/charters#Charter", name: "Charter" };
    const label = createElement(SelectionToChat, { projectId: "fictional", subject: term, children: createElement("p", null, "Urkunde") });
    await act(async () => { root.render(createElement(SelectionToChat, { projectId: "fictional", subject: term, children: label })); await Promise.resolve(); });
    await select("Urkunde");
    await ask();
    expect(tray()).toEqual([{ ...term, quote: "Urkunde" }]);
  });

  it("offers to open a Thread beside when no chat is in view, and not below a Thread's own entries", async () => {
    SPLIT.isOpen = false;
    await select("Abbot Wido");
    await ask();
    const openBeside = () => [...document.querySelectorAll("button")].some((found) => found.textContent === i18n.t("chatReferences.openChat"));
    expect(openBeside()).toBe(true);
    await act(async () => { root.render(createElement(SelectionToChat, { projectId: "fictional", subject: SEGMENT, chatOnPage: true, children: createElement("p", null, "Prior Hartmut") })); await Promise.resolve(); });
    await select("Prior Hartmut");
    await ask();
    expect(openBeside()).toBe(false);
  });

  it("goes as the outer thing when the selection lies outside the inner one", async () => {
    await select("Witnesses");
    await ask();
    expect(tray()).toEqual([{ ...SET, quote: "Witnesses" }]);
  });
});
