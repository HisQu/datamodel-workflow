import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { useChatReferences } from "../../../chatReferences";
import { atEndOf } from "../../entries/logFollow";
import { responseDefinition, reviewPartOf } from "../../entries/humanStepResponse";
import { scrollPaneOf } from "../runMargins";

/**
 * What brought the message box back during the review `request`: the reader scrolled to the Run's end (`end`), asked
 * about something with "Ask a question" (`ask`), opened it by its button (`button`), or chose "Request a correction"
 * (`correction`), which is written in the review's own talk, so the cursor goes there, not into the box.
 */
export interface ComposerOpening {
  readonly request: number;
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
}

/**
 * Whether the Run's message box shows. While a review waits in a Run an agent answers in, the review has the room: the
 * box starts collapsed and comes back for that review once it is opened (Daniel, via Johannes, 28 Nov 01:42,
 * HisQu/datamodel-workflow#255), or while the chat holds something asked about, so it never hides what was sent there.
 * A review that asks anew starts collapsed again. Anywhere else it shows as it always did.
 */
export function composerShown({ request, agentAnswers, opened, asked }: ComposerFacts): boolean {
  if (!collapsesFor(request, agentAnswers)) return true;
  return asked || opened?.request === request.number;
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
 * The one owner of whether the Run page's message box shows (`composerShown`), at the waiting step `request`, on the page
 * `page` in its scroll pane, with the box in `composer`. Scrolling to the pane's end by the reader's own hand opens it and
 * keeps the end in view; the page's own scrolling, as to a step that comes into view, never does. Asking about something
 * or its button opens it with the cursor in it; a correction (`open("correction")`) opens it. Each opening acts once.
 */
export function useReviewComposer(request: ThreadEntry | null, agentAnswers: boolean, projectId: string, page: HTMLElement | null, composer: HTMLElement | null) {
  const [opened, setOpened] = useState<ComposerOpening | null>(null);
  const asked = useChatReferences(projectId).length;
  const [askedBefore, setAskedBefore] = useState(asked);
  const collapsing = collapsesFor(request, agentAnswers);
  const shown = composerShown({ request, agentAnswers, opened, asked: asked > 0 });
  const open = useCallback((by: ComposerOpening["by"]) => {
    if (request !== null) setOpened({ request: request.number, by });
  }, [request]);
  // Something newly asked about in the chat during a review opens the box for it, with the cursor in it.
  if (asked !== askedBefore) {
    setAskedBefore(asked);
    if (asked > askedBefore && collapsing) open("ask");
  }

  const number = request?.number ?? null;
  useEffect(() => {
    const pane = page === null ? null : scrollPaneOf(page);
    if (pane === null || shown || number === null) return undefined;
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
      if (byReader && atEndOf(pane)) setOpened({ request: number, by: "end" });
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
  }, [page, shown, number]);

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

  return { shown, open };
}

/** A key typed into a field, which moves its caret, not the view. */
function typedInField(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
}
