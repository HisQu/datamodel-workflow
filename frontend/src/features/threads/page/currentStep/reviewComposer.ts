import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { CHAT_SELECTION_ITEM, CHAT_SELECTION_OFFERED, useChatReferences } from "../../../chatReferences";
import { keepComposerCollapsed, keepComposerOpen, useComposerChoice } from "../../preferences/composerChoice";
import { atEndOf } from "../../entries/logFollow";
import { responseDefinition, reviewPartOf } from "../../entries/humanStepResponse";
import { selectedRangeIn } from "../../../../shared/selection/selectedRange";
import { scrollPaneOf } from "../../../../shared/layout/scrollPane";

/**
 * The last thing done to the message box; the newest wins.
 * - `collapse`: the person collapsed it by its chevron, in this Run or in another one in this window.
 * - `ask`: something was asked about in the chat ("Ask a question"); it holds while the chat holds something. `focus`:
 *   the box could have been collapsed then, so the cursor goes into it.
 * - `end`, `button`, `correction`, `selection` at the waiting step `request` (`null` when none waits): the reader
 *   scrolled to the Run's end, pressed the chevron, chose "Request a correction", which is written in the review's own
 *   talk, so the cursor goes there, not into the box, or selected a passage that offers the chat: it stays selected for
 *   its "Ask a question", so the cursor stays, and the view moves up only as far as keeps the passage's item above the
 *   box, as it does again when what was asked about it grows the box. Each holds while the Run stays at that step.
 */
export type ComposerAct =
  | { readonly by: "collapse" }
  | { readonly by: "ask"; readonly focus: boolean }
  | { readonly by: "end" | "button" | "correction" | "selection"; readonly request: number | null };

export interface ComposerFacts {
  /** The waiting step the Run is at; `null` when none waits. */
  readonly request: ThreadEntry | null;
  /** Whether an agent answers in this Run, so the box is a message box (module C's `needs.llm`). */
  readonly agentAnswers: boolean;
  readonly last: ComposerAct | null;
  /** The chat holds something asked about. */
  readonly asked: boolean;
  /** The person keeps the box collapsed: their own view setting. */
  readonly keptCollapsed: boolean;
}

/**
 * Why the Run's message box is collapsed to its bar, or `null` when it shows. Only a message box collapses: a Run no
 * agent answers in stays as it was. An opening newer than the last collapse shows it: an ask while the chat holds
 * something, the others while the Run stays at their step. Otherwise:
 * - `chosen`: the person collapsed it, for more room for the Run (Johannes, 30 Nov 10:20); it stays so in every Run
 *   until they open it by its chevron, and a newer collapse wins over any older opening.
 * - `review`: a review waits, and the review has the room (Daniel, via Johannes, 28 Nov 01:42,
 *   HisQu/datamodel-workflow#255: it comes back "when you mark or correct something with the agent"). It comes back
 *   while the chat holds something asked about, so it never hides what was sent there; a review that asks anew starts
 *   collapsed again.
 */
export type ComposerCollapse = "chosen" | "review";

export function composerCollapse({
  request,
  agentAnswers,
  last,
  asked,
  keptCollapsed,
}: ComposerFacts): ComposerCollapse | null {
  if (
    !agentAnswers ||
    (last?.by === "ask" && asked) ||
    (last !== null && "request" in last && last.request === (request?.number ?? null))
  )
    return null;
  if (keptCollapsed) return "chosen";
  return collapsesFor(request, agentAnswers) && !asked ? "review" : null;
}

/** A review waits, in a Run whose box is a message box: the box may collapse. */
function collapsesFor(request: ThreadEntry | null, agentAnswers: boolean): request is ThreadEntry {
  return agentAnswers && request !== null && isReview(request);
}

/** A waiting step that reviews something: its response has the reviews' common part. */
function isReview(request: ThreadEntry): boolean {
  return (
    request.payload.kind === "human_step_requested" &&
    reviewPartOf(responseDefinition(request.payload.response)) !== null
  );
}

/** How long after the reader's own scrolling input a scroll still counts as theirs. */
const READER_SCROLL_MS = 1500;
const DOWN_KEYS = new Set(["End", "PageDown", "ArrowDown", " "]);
/** Room kept above a selected passage when the view moves up for the box. */
const PASSAGE_GAP_PX = 8;

/**
 * The one owner of whether the Run page's message box shows (`composerCollapse`), at the waiting step `request`, on the
 * page `page` in its scroll pane, with the box in `composer`. During a review, scrolling to the pane's end by the reader's
 * own hand opens it and keeps the end in view; the page's own scrolling, as to a step that comes into view, never does;
 * a box the person collapsed stays so. Selecting a passage that offers the chat in the page (`CHAT_SELECTION_OFFERED`)
 * opens it during a review, leaves the selection as it is and moves the view up as far as keeps the passage and its
 * item's actions in view. Asking about something or its chevron opens it with the cursor in it; a correction
 * (`open("correction")`) opens it. Each act moves the view or the cursor once. `toggle` is the chevron's: collapsing
 * keeps the box collapsed by the person's choice and closes it in every Run of this window; opening it ends that choice.
 */
export function useReviewComposer(
  request: ThreadEntry | null,
  agentAnswers: boolean,
  projectId: string,
  page: HTMLElement | null,
  composer: HTMLElement | null,
) {
  const [last, setLast] = useState<ComposerAct | null>(null);
  const asked = useChatReferences(projectId).length;
  // From none: what the chat already holds when the Run opens, asked about elsewhere, counts as newly asked.
  const [askedBefore, setAskedBefore] = useState(0);
  const { keptCollapsed, collapses } = useComposerChoice();
  const [collapsesBefore, setCollapsesBefore] = useState(collapses);
  const number = request?.number ?? null;
  // The acts of this render, newest last; one state update, so none of them undoes another.
  let next = last;
  // An opening at a step ends once the Run leaves it, so it never comes back with a later step.
  if (next !== null && "request" in next && next.request !== number) next = null;
  if (collapses !== collapsesBefore) {
    setCollapsesBefore(collapses);
    next = { by: "collapse" };
  }
  if (asked !== askedBefore) {
    setAskedBefore(asked);
    if (asked > askedBefore) next = { by: "ask", focus: keptCollapsed || collapsesFor(request, agentAnswers) };
  }
  if (next !== last) setLast(next);
  const collapse = composerCollapse({ request, agentAnswers, last: next, asked: asked > 0, keptCollapsed });
  const shown = collapse === null;
  const open = useCallback(
    (by: "end" | "correction" | "selection") => {
      setLast({ by, request: number });
    },
    [number],
  );
  const toggle = useCallback(() => {
    if (shown) {
      keepComposerCollapsed();
    } else {
      setLast({ by: "button", request: number });
      if (keptCollapsed) keepComposerOpen();
    }
  }, [shown, keptCollapsed, number]);

  useEffect(() => {
    const pane = page === null ? null : scrollPaneOf(page);
    if (page === null || pane === null || collapse !== "review") return undefined;
    const onSelection = () => {
      open("selection");
    };
    // The reader's own input that scrolls: a wheel or key down, a touch, a press on the scrollbar while held.
    let readerAt = -Infinity;
    let pressed = false;
    const onInput = (event: Event) => {
      if (event instanceof KeyboardEvent && (!DOWN_KEYS.has(event.key) || typedInField(event.target))) return;
      if (event instanceof WheelEvent && event.deltaY <= 0) return;
      readerAt = performance.now();
    };
    const onPress = () => {
      pressed = true;
      readerAt = performance.now();
    };
    const onRelease = () => {
      pressed = false;
    };
    const onScroll = () => {
      const byReader = pressed || performance.now() - readerAt < READER_SCROLL_MS;
      if (byReader && atEndOf(pane)) open("end");
    };
    pane.addEventListener("wheel", onInput, { passive: true });
    pane.addEventListener("keydown", onInput);
    pane.addEventListener("touchmove", onInput, { passive: true });
    pane.addEventListener("pointerdown", onPress);
    window.addEventListener("pointerup", onRelease);
    pane.addEventListener("scroll", onScroll, { passive: true });
    page.addEventListener(CHAT_SELECTION_OFFERED, onSelection);
    return () => {
      page.removeEventListener(CHAT_SELECTION_OFFERED, onSelection);
      pane.removeEventListener("wheel", onInput);
      pane.removeEventListener("keydown", onInput);
      pane.removeEventListener("touchmove", onInput);
      pane.removeEventListener("pointerdown", onPress);
      window.removeEventListener("pointerup", onRelease);
      pane.removeEventListener("scroll", onScroll);
    };
  }, [page, collapse, open]);

  // Each act moves the view or the cursor once, as soon as the box shows and what it moves exists.
  const acted = useRef<ComposerAct | null>(null);
  useLayoutEffect(() => {
    if (last === null || !shown || last === acted.current) return;
    if (last.by === "end") {
      // The box grew over what the reader scrolled down to: the end stays in view above it.
      const pane = page === null ? null : scrollPaneOf(page);
      if (pane === null) return;
      pane.scrollTo({ top: pane.scrollHeight });
    } else {
      // Opened for a selected passage, or grown by what was asked about it: the passage's item stays above the box.
      if ((last.by === "selection" || last.by === "ask") && page !== null && composer !== null)
        keepSelectionAbove(page, composer);
      if (last.by === "button" || (last.by === "ask" && last.focus)) {
        const field = composer?.querySelector("textarea");
        if (field === null || field === undefined) return;
        field.focus({ preventScroll: true });
      }
    }
    acted.current = last;
  }, [last, shown, page, composer]);

  return { shown, open, toggle };
}

/**
 * The box grew over the steps' last lines: the view moves up as far as keeps the passage selected in `page` and its
 * item, its actions included (`CHAT_SELECTION_ITEM`), above the box `composer`; never so far that the passage's start
 * leaves the pane's view.
 */
function keepSelectionAbove(page: HTMLElement, composer: HTMLElement): void {
  const pane = scrollPaneOf(page);
  const range = selectedRangeIn(page);
  if (pane === null || range === null) return;
  const start = range.startContainer instanceof Element ? range.startContainer : range.startContainer.parentElement;
  const item = start?.closest(`[${CHAT_SELECTION_ITEM}]`) ?? null;
  const passage = range.getBoundingClientRect();
  const hidden =
    (item?.getBoundingClientRect() ?? passage).bottom + PASSAGE_GAP_PX - composer.getBoundingClientRect().top;
  const room = passage.top - pane.getBoundingClientRect().top - PASSAGE_GAP_PX;
  const by = Math.min(hidden, room);
  if (by > 0) pane.scrollBy({ top: by });
}

/** A key typed into a field, which moves its caret, not the view. */
function typedInField(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
  );
}
