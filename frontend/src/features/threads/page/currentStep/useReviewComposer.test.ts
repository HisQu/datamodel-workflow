// @vitest-environment happy-dom
import { act, createElement, Fragment, useLayoutEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { keepComposerCollapsed, keepComposerOpen } from "../../preferences/composerChoice";
import { CHAT_SELECTION_ITEM, CHAT_SELECTION_OFFERED } from "../../../chatReferences";
import { pressInEditor } from "../../../../ui/content/source/monaco/editorInput.test.fixture";
import { useReviewComposer } from "./reviewComposer";

// Spec: Johannes, 30 Nov 10:20 (IM-THREAD): the person collapses the Run's message box by its chevron and opens it again;
// the choice is this browser's. Ask and Correction still open it (the brief); a collapse closes it in every Run of the
// window, and an ask that comes with a step change holds (Sol re-checks). Fictional entries and references only.
let references: readonly unknown[];
vi.mock("../../../chatReferences", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useChatReferences: () => references,
}));

const review = (number: number) =>
  ({
    number,
    author: { kind: "agent" },
    payload: {
      kind: "human_step_requested",
      response: { kind: "review_change_set", input: "change_set", talk: "agent" },
      inputs: [],
    },
  }) as unknown as ThreadEntry;
const ASKED = [{ kind: "fictional" }];

type View = ReturnType<typeof useReviewComposer>;
const views = new Map<string, View>();
const seen = (name: string, view: View) => {
  views.set(name, view);
};
function Run({
  name,
  request,
  composer,
  page,
}: {
  name: string;
  request: ThreadEntry | null;
  composer: HTMLElement | null;
  page: HTMLElement | null;
}) {
  const view = useReviewComposer(request, true, "fictional-project", page, composer);
  useLayoutEffect(() => {
    seen(name, view);
  });
  return null;
}
const run = (name: string) =>
  views.get(name) ??
  (() => {
    throw new Error(`no Run ${name}`);
  })();

let root: Root;
let box: HTMLDivElement;
let field: HTMLTextAreaElement;
const show = (
  runs: Record<string, { request: ThreadEntry | null; composer?: HTMLElement | null; page?: HTMLElement | null }>,
) =>
  act(async () => {
    root.render(
      createElement(
        Fragment,
        null,
        ...Object.entries(runs).map(([name, { request, composer = box, page = null }]) =>
          createElement(Run, { key: name, name, request, composer, page }),
        ),
      ),
    );
    await Promise.resolve();
  });
const press = (name: string, action: (view: View) => void) =>
  act(async () => {
    action(run(name));
    await Promise.resolve();
  });

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  references = [];
  keepComposerOpen();
  views.clear();
  box = document.createElement("div");
  field = document.createElement("textarea");
  box.append(field);
  document.body.append(box);
  root = createRoot(document.createElement("div"));
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  box.remove();
});

it("collapses by the chevron, keeps that in this browser for the next Run, and opens again by it", async () => {
  await show({ a: { request: null } });
  expect(run("a").shown).toBe(true);
  await press("a", (view) => {
    view.toggle();
  });
  expect(run("a").shown).toBe(false);
  expect(window.localStorage.getItem("dmw.run.composerCollapsed")).toBe("collapsed");

  await show({ b: { request: null } });
  expect(run("b").shown).toBe(false);
  await press("b", (view) => {
    view.toggle();
  });
  expect(run("b").shown).toBe(true);
  expect(window.localStorage.getItem("dmw.run.composerCollapsed")).toBeNull();
  expect(document.activeElement).toBe(field);
});

it("closes the box in every Run of the window when one is collapsed, also when the choice already was collapsed", async () => {
  keepComposerCollapsed();
  await show({ a: { request: review(21) }, b: { request: review(30) } });
  await press("a", (view) => {
    view.open("correction");
  });
  await press("b", (view) => {
    view.open("correction");
  });
  expect([run("a").shown, run("b").shown]).toEqual([true, true]);

  await press("b", (view) => {
    view.toggle();
  });
  expect([run("a").shown, run("b").shown]).toEqual([false, false]);
});

it("keeps an ask that comes in the same moment as the Run's next step", async () => {
  keepComposerCollapsed();
  await show({ a: { request: review(21) } });
  await press("a", (view) => {
    view.open("correction");
  });
  expect(run("a").shown).toBe(true);

  references = ASKED;
  await show({ a: { request: review(25) } });
  expect(run("a").shown).toBe(true);
});

it("shows what the chat holds when a Run opens with its box collapsed, with the cursor in it once the box exists", async () => {
  keepComposerCollapsed();
  references = ASKED;
  await show({ a: { request: null, composer: null } });
  expect(run("a").shown).toBe(true);
  await show({ a: { request: null } });
  expect(document.activeElement).toBe(field);

  // Sent: the chat is empty, and the person's choice holds again.
  references = [];
  await show({ a: { request: null } });
  expect(run("a").shown).toBe(false);
});

/** A Run page in its scroll pane, with a statement in it whose passage offers the chat when selected. */
function runPage() {
  const pane = document.createElement("div");
  pane.style.overflowY = "auto";
  const page = document.createElement("div");
  const item = document.createElement("li");
  item.setAttribute(CHAT_SELECTION_ITEM, "");
  const passage = document.createElement("p");
  passage.textContent = "Abbot Wido of Sonstwo";
  const correction = document.createElement("button");
  correction.textContent = "Request a correction";
  item.append(passage, correction);
  page.append(item);
  pane.append(page);
  document.body.append(pane);
  panes.push(pane);
  const selectPassage = () =>
    act(async () => {
      const range = document.createRange();
      range.selectNodeContents(passage);
      window.getSelection()?.removeAllRanges();
      window.getSelection()?.addRange(range);
      passage.dispatchEvent(new Event(CHAT_SELECTION_OFFERED, { bubbles: true }));
      await Promise.resolve();
    });
  return { pane, page, item, selectPassage };
}
const panes: HTMLElement[] = [];
afterEach(() => {
  for (const pane of panes.splice(0)) pane.remove();
  window.getSelection()?.removeAllRanges();
  vi.restoreAllMocks();
});
/** A layout box `height` high whose top is at `top`, as the browser measures it. */
const measured = (top: number, height: number) =>
  ({ top, bottom: top + height, height, left: 0, right: 0, width: 0, x: 0, y: top, toJSON: () => ({}) }) as DOMRect;

it("brings the box back during a review when a passage in the Run is selected, leaving the selection where it is (#255)", async () => {
  const { page, selectPassage } = runPage();
  await show({ a: { request: review(21), page } });
  expect(run("a").shown).toBe(false);
  await selectPassage();
  expect(run("a").shown).toBe(true);
  expect(document.activeElement).not.toBe(field);

  // A review that asks anew has the room again.
  await show({ a: { request: review(25), page } });
  expect(run("a").shown).toBe(false);
});

// Spec: #255: the box comes back when the reader scrolls to the end; a key typed into the source editor scrolls
// nothing (#356).
it("brings the box back when the reader's key reaches the end, not for one typed into the source editor", async () => {
  const { pane, page } = runPage();
  await show({ a: { request: review(21), page } });
  const reachEnd = (key: () => void) =>
    act(async () => {
      key();
      pane.dispatchEvent(new Event("scroll"));
      await Promise.resolve();
    });
  await reachEnd(() => {
    pressInEditor("End", page);
  });
  expect(run("a").shown).toBe(false);
  await reachEnd(() => page.dispatchEvent(new KeyboardEvent("keydown", { key: "End", bubbles: true })));
  expect(run("a").shown).toBe(true);
});

it("keeps the box the person collapsed collapsed when a passage is selected", async () => {
  keepComposerCollapsed();
  const { page, selectPassage } = runPage();
  await show({ a: { request: review(21), page } });
  await selectPassage();
  expect(run("a").shown).toBe(false);
});

it("moves the view up as far as keeps the selected statement and its actions above the box, never so far that the passage's start leaves the pane (Sol P2, re-check)", async () => {
  const { pane, page, item, selectPassage } = runPage();
  const scrolled = vi.fn();
  pane.scrollBy = scrolled as typeof pane.scrollBy;
  vi.spyOn(pane, "getBoundingClientRect").mockReturnValue(measured(0, 1000));
  // The open box starts 820 px down; the statement's card, its "Request a correction" included, ends at 900 px.
  vi.spyOn(box, "getBoundingClientRect").mockReturnValue(measured(820, 180));
  const card = vi.spyOn(item, "getBoundingClientRect").mockReturnValue(measured(760, 140));
  const passageAt = vi.spyOn(Range.prototype, "getBoundingClientRect").mockReturnValue(measured(780, 20));
  await show({ a: { request: review(21), page } });
  await selectPassage();
  expect(scrolled).toHaveBeenLastCalledWith({ top: 88 });

  // On a narrow screen the card is taller than the room above the box: the passage's start stays in view.
  card.mockReturnValue(measured(30, 960));
  passageAt.mockReturnValue(measured(40, 20));
  await show({ a: { request: review(25), page } });
  await selectPassage();
  expect(scrolled).toHaveBeenLastCalledWith({ top: 32 });

  // A card the box leaves in view doesn't move.
  card.mockReturnValue(measured(400, 200));
  passageAt.mockReturnValue(measured(420, 20));
  await show({ a: { request: review(30), page } });
  await selectPassage();
  expect(scrolled).toHaveBeenCalledTimes(2);
  // keeps the selected statement's actions above the box when what was asked about the passage grows the box (re-check walk, 380 px).
  {
    const { pane, page, item, selectPassage } = runPage();
    const scrolled = vi.fn();
    pane.scrollBy = scrolled as typeof pane.scrollBy;
    vi.spyOn(pane, "getBoundingClientRect").mockReturnValue(measured(0, 1000));
    vi.spyOn(box, "getBoundingClientRect").mockReturnValue(measured(820, 180));
    vi.spyOn(item, "getBoundingClientRect").mockReturnValue(measured(760, 140));
    vi.spyOn(Range.prototype, "getBoundingClientRect").mockReturnValue(measured(780, 20));
    await show({ a: { request: null, page } });
    await selectPassage();
    expect(scrolled).not.toHaveBeenCalled();

    references = ASKED;
    await show({ a: { request: null, page } });
    expect(scrolled).toHaveBeenLastCalledWith({ top: 88 });
  }
});
