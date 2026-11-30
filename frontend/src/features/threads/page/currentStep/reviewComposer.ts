import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { useChatReferences } from "../../../chatReferences";
import { changePreferences, useUserPreferences } from "../../../profile";
import { atEndOf } from "../../entries/logFollow";
import { responseDefinition, reviewPartOf } from "../../entries/humanStepResponse";
import { scrollPaneOf } from "../runMargins";

/**
 * What brought the message box back at the waiting step `request` (`null` when none waits): the reader scrolled to the
 * Run's end (`end`), asked about something with "Ask a question" (`ask`), opened it by its chevron (`button`), or chose
 * "Request a correction" (`correction`), which is written in the review's own talk, so the cursor goes there, not into
 * the box. An opening lasts while the Run stays at that step.
 */
export interface ComposerOpening {
  readonly request: number | null;
  readonly by: "end" | "ask" | "button" | "correction";
}

export interface ComposerFacts {
  /** The waiting step the Run is at; `null` when none waits. */
  readonly request: ThreadEntry | null;
  /** Whether an agent answers in this Run, so the box is a message box (module C's `needs.llm`). */
  readonly agentAnswers: boolean;
  readonly opened: ComposerOpening | null;
  /** The chat holds something asked about. */
  readonly asked: boolean;
  /** The person keeps the box collapsed: their own view setting. */
  readonly keptCollapsed: boolean;
}

/**
 * Why the Run's message box is collapsed to its bar, or `null` when it shows. Only a message box collapses: a Run no
 * agent answers in stays as it was.
 * - `chosen`: the person collapsed it, for more room for the Run (Johannes, 30 Nov 10:20); it stays so in every Run
 *   until they open it by its chevron. Asking or correcting something opens it for the step the Run is at.
 * - `review`: a review waits, and the review has the room (Daniel, via Johannes, 28 Nov 01:42,
 *   HisQu/datamodel-workflow#255). It comes back for that review once opened, or while the chat holds something asked
 *   about, so it never hides what was sent there; a review that asks anew starts collapsed again.
 */
export type ComposerCollapse = "chosen" | "review";

export function composerCollapse({ request, agentAnswers, opened, asked, keptCollapsed }: ComposerFacts): ComposerCollapse | null {
  if (!agentAnswers || (opened !== null && opened.request === (request?.number ?? null))) return null;
  if (keptCollapsed) return "chosen";
  return collapsesFor(request, agentAnswers) && !asked ? "review" : null;
}

/** A review waits, in a Run whose box is a message box: the box may collapse. */
function collapsesFor(request: ThreadEntry | null, agentAnswers: boolean): request is ThreadEntry {
  return agentAnswers && request !== null && isReview(request);
}

/** A waiting step that reviews something: its response has the reviews' common part. */
function isReview(request: ThreadEntry): boolean {
  return request.payload.kind === "human_step_requested" && reviewPartOf(responseDefinition(request.payload.response)) !== null;
}

/** How long after the reader's own scrolling input a scroll still counts as theirs. */
const READER_SCROLL_MS = 1500;
const DOWN_KEYS = new Set(["End", "PageDown", "ArrowDown", " "]);

/**
 * The one owner of whether the Run page's message box shows (`composerCollapse`), at the waiting step `request`, on the
 * page `page` in its scroll pane, with the box in `composer`. During a review, scrolling to the pane's end by the reader's
 * own hand opens it and keeps the end in view; the page's own scrolling, as to a step that comes into view, never does;
 * a box the person collapsed stays so. Asking about something or its chevron opens it with the cursor in it; a correction
 * (`open("correction")`) opens it. Each opening acts once. `toggle` is the chevron's: collapsing keeps the box collapsed
 * by the person's choice, opening it ends that choice.
 */
export function useReviewComposer(request: ThreadEntry | null, agentAnswers: boolean, projectId: string, page: HTMLElement | null, composer: HTMLElement | null) {
  const [opened, setOpened] = useState<ComposerOpening | null>(null);
  const asked = useChatReferences(projectId).length;
  // From none: what the chat already holds when the Run opens, asked about elsewhere, counts as newly asked (Sol r1 P2-1).
  const [askedBefore, setAskedBefore] = useState(0);
  const keptCollapsed = useUserPreferences().preferences.composerCollapsed;
  const number = request?.number ?? null;
  // An opening ends once the Run leaves its step, so it never comes back with a later step (Sol r1 P2-2).
  if (opened !== null && opened.request !== number) setOpened(null);
  const collapse = composerCollapse({ request, agentAnswers, opened, asked: asked > 0, keptCollapsed });
  const shown = collapse === null;
  const open = useCallback((by: ComposerOpening["by"]) => {
    setOpened({ request: number, by });
  }, [number]);
  const toggle = useCallback(() => {
    if (shown) {
      setOpened(null);
      if (!keptCollapsed) void changePreferences({ composerCollapsed: true });
    } else {
      open("button");
      if (keptCollapsed) void changePreferences({ composerCollapsed: false });
    }
  }, [shown, keptCollapsed, open]);
  // Something newly asked about in the chat while the box may be collapsed opens it for it, with the cursor in it.
  if (asked !== askedBefore) {
    setAskedBefore(asked);
    if (asked > askedBefore && agentAnswers && (keptCollapsed || collapsesFor(request, agentAnswers))) open("ask");
  }

  useEffect(() => {
    const pane = page === null ? null : scrollPaneOf(page);
    if (pane === null || collapse !== "review") return undefined;
    // The reader's own input that scrolls: a wheel or key down, a touch, a press on the scrollbar while held.
    let readerAt = -Infinity;
    let pressed = false;
    const onInput = (event: Event) => {
      if (event instanceof KeyboardEvent && (!DOWN_KEYS.has(event.key) || typedInField(event.target))) return;
      if (event instanceof WheelEvent && event.deltaY <= 0) return;
      readerAt = performance.now();
    };
    const onPress = () => { pressed = true; readerAt = performance.now(); };
    const onRelease = () => { pressed = false; };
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
    return () => {
      pane.removeEventListener("wheel", onInput);
      pane.removeEventListener("keydown", onInput);
      pane.removeEventListener("touchmove", onInput);
      pane.removeEventListener("pointerdown", onPress);
      window.removeEventListener("pointerup", onRelease);
      pane.removeEventListener("scroll", onScroll);
    };
  }, [page, collapse, open]);

  // An opening acts once, for the review it was made at: an older review's never moves the view again (Sol r1 P2-3).
  const acted = useRef<ComposerOpening | null>(null);
  useLayoutEffect(() => {
    if (opened === null || !shown || opened === acted.current || opened.request !== number) return;
    acted.current = opened;
    if (opened.by === "end") {
      // The box grew over what the reader scrolled down to: the end stays in view above it.
      const pane = page === null ? null : scrollPaneOf(page);
      pane?.scrollTo({ top: pane.scrollHeight });
    } else if (opened.by !== "correction") {
      composer?.querySelector("textarea")?.focus({ preventScroll: true });
    }
  }, [opened, shown, number, page, composer]);

  return { shown, open, toggle };
}

/** A key typed into a field, which moves its caret, not the view. */
function typedInField(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
}
