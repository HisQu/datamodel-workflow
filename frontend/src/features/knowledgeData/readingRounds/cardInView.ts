import { scrollPaneOf } from "../../../shared/layout/scrollPane";

/** The regest view's sticky bands over its cards: the control row and the pinned text (theme/base/pinned-reading.css). */
const BANDS = ".app-regest-controls, .app-pinned-text";
const GAP = 8;

/**
 * Brings the statement card that holds `element` into the part of its pane the sticky bands leave free, by their height
 * as it is now: its head first, then as much of it as fits (the owner's image check, 15 Dec: a judged card under the
 * band, a choice opened below the fold). Scrolls only as far as needed. A choice opened (`open`) on a card taller than
 * the free part shows its start before the card's head: the reader acts on it; a `report` on its marked words shows
 * whole, its heading (which quotes the words) at most up to the band.
 */
export function showCard(element: HTMLElement, mode: "save" | "open" | "report" = "save"): void {
  const card = element.closest<HTMLElement>(".app-statement-card") ?? element;
  const pane = scrollPaneOf(card);
  const view = pane?.getBoundingClientRect() ?? { top: 0, bottom: window.innerHeight };
  // A band covers the pane's top while it is stuck there; one further down is in the flow, above its own cards.
  const middle = (view.top + view.bottom) / 2;
  const top = Math.max(view.top, ...[...card.ownerDocument.querySelectorAll(BANDS)].map((band) => band.getBoundingClientRect()).filter((band) => band.top < middle).map((band) => band.bottom));
  const { top: head, bottom: end } = card.getBoundingClientRect();
  const under = head - top - GAP;
  const fits = under < 0 ? under : Math.max(0, Math.min(end - view.bottom + GAP, under));
  const choice = element.getBoundingClientRect();
  const by = mode === "save" ? fits
    : Math.max(fits, mode === "open" ? choice.top + Math.min(choice.height, (view.bottom - top) / 2) - view.bottom : Math.min(choice.bottom - view.bottom + GAP, choice.top - top - GAP));
  if (by !== 0) (pane ?? window).scrollBy({ top: by });
  showWords(card, middle);
}

/** The pinned text, in its own scroll, keeps the card's marked words in view (the regest view's `data-evidence-keys`). */
function showWords(card: HTMLElement, middle: number): void {
  const keys = (card.dataset["statements"] ?? "").split(" ").filter((key) => key !== "");
  const pinned = [...card.ownerDocument.querySelectorAll<HTMLElement>(".app-pinned-text")].find((band) => band.getBoundingClientRect().top < middle);
  const words = keys.length === 0 ? null : pinned?.querySelector(keys.map((key) => `[data-evidence-keys~=${JSON.stringify(key)}]`).join(", "));
  if (pinned === undefined || words == null) return;
  const [band, marked] = [pinned.getBoundingClientRect(), words.getBoundingClientRect()];
  if (marked.top < band.top || marked.bottom > band.bottom) pinned.scrollBy({ top: marked.top - band.top - (band.height - marked.height) / 2 });
}
