/** What a viewer does that ends the hold: their own scroll, click or key. Scroll events alone can't tell, as the hold scrolls too. */
const VIEWER_INPUT = ["wheel", "touchstart", "pointerdown", "keydown"] as const;

/** How long a step's top is held at most while its content loads: only a guard against holding forever, as the viewer's
 * own move ends it at once (the orchestrator, 15 Dec 01:41: 30 s; a review on a loaded host took 12 s). */
export const HOLD_STEP_TOP_MS = 30_000;

/**
 * Brings a step that waits for the viewer into view at its top and keeps it there while its content grows, such as a
 * review that loads after the step came into view: by itself the first scroll stops at the page's end, short of the top
 * (F7, 15 Dec: the first screen showed the log's tail above the step). It ends at the viewer's first scroll, click or
 * key, or at its first growth after `HOLD_STEP_TOP_MS`. Returns the end, for the step that stops waiting.
 */
export function holdStepTop(step: HTMLElement, now: () => number = () => performance.now()): () => void {
  // No timer of its own: growth after the deadline ends the hold instead of aligning (`request-lifecycle`).
  const deadline = now() + HOLD_STEP_TOP_MS;
  const align = () => {
    if (now() > deadline) end();
    else step.scrollIntoView({ block: "start" });
  };
  const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(align);
  const end = () => {
    observer?.disconnect();
    for (const name of VIEWER_INPUT) window.removeEventListener(name, end, true);
  };
  align();
  observer?.observe(step);
  for (const name of VIEWER_INPUT) window.addEventListener(name, end, { capture: true, passive: true });
  return end;
}
