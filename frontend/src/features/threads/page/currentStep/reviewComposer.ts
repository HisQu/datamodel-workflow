import { useEffect, useLayoutEffect, useState } from "react";
import type { ThreadEntry } from "../../../../api/threads/liveMessages";
import { useChatReferences } from "../../../chatReferences";
import { atEndOf } from "../../entries/logFollow";
import { responseDefinition, reviewPartOf } from "../../entries/humanStepResponse";
import { scrollPaneOf } from "../runMargins";

/**
 * What brought the message box back during the review `request`: the reader reached the Run's end (`end`), asked about
 * something with "Ask a question" (`ask`), or opened it by its button (`button`).
 */
export interface ComposerOpening {
  readonly request: number;
  readonly by: "end" | "ask" | "button";
}

/**
 * Whether the Run's message box shows. While a review waits, the review has the room: the box starts collapsed and comes
 * back for that review once it is opened (Daniel, via Johannes, 28 Nov 01:42, HisQu/datamodel-workflow#255), or while
 * the chat holds something asked about, so it never hides what was sent there. A review that asks anew starts collapsed
 * again. Outside a review it always shows.
 */
export function composerShown(request: ThreadEntry | null, opened: ComposerOpening | null, asked: boolean): boolean {
  if (request === null || !isReview(request)) return true;
  return asked || opened?.request === request.number;
}

/** A waiting step that reviews something: its response has the reviews' common part. */
function isReview(request: ThreadEntry): boolean {
  return request.payload.kind === "human_step_requested" && reviewPartOf(responseDefinition(request.payload.response)) !== null;
}

/**
 * The one owner of whether the Run page's message box shows (`composerShown`), for the waiting step `request`, on the
 * page `page` in its scroll pane, with the box in `composer`. Reaching the pane's end opens it and keeps the end in view;
 * asking about something or its button opens it with the cursor in it.
 */
export function useReviewComposer(request: ThreadEntry | null, projectId: string, page: HTMLElement | null, composer: HTMLElement | null) {
  const [opened, setOpened] = useState<ComposerOpening | null>(null);
  const asked = useChatReferences(projectId).length;
  const [askedBefore, setAskedBefore] = useState(asked);
  const shown = composerShown(request, opened, asked > 0);
  const open = (by: ComposerOpening["by"]) => {
    if (request !== null) setOpened({ request: request.number, by });
  };
  // Something newly asked about in the chat opens it, wherever it was asked.
  if (asked !== askedBefore) {
    setAskedBefore(asked);
    if (asked > askedBefore && !shown) open("ask");
  }

  useEffect(() => {
    const pane = page === null ? null : scrollPaneOf(page);
    if (pane === null || shown || request === null) return undefined;
    const number = request.number;
    const onScroll = () => {
      if (atEndOf(pane)) setOpened({ request: number, by: "end" });
    };
    pane.addEventListener("scroll", onScroll, { passive: true });
    return () => { pane.removeEventListener("scroll", onScroll); };
  }, [page, shown, request]);

  useLayoutEffect(() => {
    if (opened === null || !shown) return;
    if (opened.by === "end") {
      // The box grew over what the reader scrolled down to: the end stays in view above it.
      const pane = page === null ? null : scrollPaneOf(page);
      pane?.scrollTo({ top: pane.scrollHeight });
    } else {
      composer?.querySelector("textarea")?.focus({ preventScroll: true });
    }
  }, [opened, shown, page, composer]);

  return { shown, open: () => { open("button"); } };
}
