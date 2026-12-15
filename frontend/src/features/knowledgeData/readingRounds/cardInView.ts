import { scrollPaneOf } from "../../../shared/layout/scrollPane";

/** The regest view's sticky bands over its cards: the control row and the pinned text (theme/base/pinned-reading.css). */
const BANDS = ".app-regest-controls, .app-pinned-text";
const GAP = 8;

/**
 * Brings the statement card that holds `element` into the part of its pane the sticky bands leave free, by their height
 * as it is now: its head first, then as much of it as fits (the owner's image check, 15 Dec: a judged card under the
 * band, a choice opened below the fold). Scrolls only as far as needed.
 */
export function showCard(element: HTMLElement): void {
  const card = element.closest<HTMLElement>(".app-statement-card") ?? element;
  const pane = scrollPaneOf(card);
  const view = pane?.getBoundingClientRect() ?? { top: 0, bottom: window.innerHeight };
  // A band covers the pane's top while it is stuck there; one further down is in the flow, above its own cards.
  const middle = (view.top + view.bottom) / 2;
  const top = Math.max(view.top, ...[...card.ownerDocument.querySelectorAll(BANDS)].map((band) => band.getBoundingClientRect()).filter((band) => band.top < middle).map((band) => band.bottom));
  const { top: head, bottom: end } = card.getBoundingClientRect();
  const by = head < top + GAP ? head - top - GAP : end > view.bottom ? Math.min(end - view.bottom + GAP, head - top - GAP) : 0;
  if (by !== 0) (pane ?? window).scrollBy({ top: by });
}
