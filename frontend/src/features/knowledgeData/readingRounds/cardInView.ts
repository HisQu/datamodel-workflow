import { scrollPaneOf } from "../../../shared/layout/scrollPane";

/** The regest view's sticky bands over its cards: the control row and the pinned text (theme/base/pinned-reading.css). */
const BANDS = ".app-regest-controls, .app-pinned-text";
const GAP = 8;
/** The options an open list keeps in view at the least, its own content scrolling away above it when it must. */
const ROWS = 4;

/**
 * Brings the card that holds `element` into the part of its pane the sticky bands leave free, by their height as it is
 * now: its head first, then as much of it as fits (the owner's image check, 15 Dec: a judged card under the band). A
 * list of errors opened (`open`) keeps the card's own content in view above it, the card's head directly under the bands
 * (the image check, 15 Dec: the reader chose an error without seeing the claim); the list takes the height left above
 * its comment and saving, at least four options, and scrolls in itself. Another choice opened on a card taller than the
 * free part shows from its start. The pinned text scrolls `marks` (statement keys; without, the card's own) into view.
 */
export function showCard(element: HTMLElement, mode: "save" | "open" = "save", marks?: readonly string[]): void {
  const card = element.closest<HTMLElement>(".app-statement-card") ?? element;
  const pane = scrollPaneOf(card);
  const view = pane?.getBoundingClientRect() ?? { top: 0, bottom: window.innerHeight };
  // A band covers the pane's top while it is stuck there; one further down is in the flow, above its own cards.
  const middle = (view.top + view.bottom) / 2;
  const top = Math.max(
    view.top,
    ...[...card.ownerDocument.querySelectorAll(BANDS)]
      .map((band) => band.getBoundingClientRect())
      .filter((band) => band.top < middle)
      .map((band) => band.bottom),
  );
  const { top: head, bottom: end } = card.getBoundingClientRect();
  const under = head - top - GAP;
  const fits = under < 0 ? under : Math.max(0, Math.min(end - view.bottom + GAP, under));
  const whole = end - head <= view.bottom - top - 2 * GAP;
  const list = mode === "open" ? element.querySelector<HTMLElement>(".app-choice-list") : null;
  let by = mode === "save" || whole ? fits : element.getBoundingClientRect().top - top - GAP;
  if (list !== null) {
    const shown = list.getBoundingClientRect();
    const least = [...list.children].slice(0, ROWS).reduce((sum, row) => sum + row.getBoundingClientRect().height, 0);
    const room = view.bottom - GAP - (element.getBoundingClientRect().bottom - shown.bottom) - (shown.top - under);
    by = under + Math.max(0, least - room);
    list.style.maxHeight = `${String(Math.max(room, least))}px`;
  }
  if (by !== 0) (pane ?? window).scrollBy({ top: by });
  showWords(card, middle, marks ?? (card.dataset["statements"] ?? "").split(" ").filter((key) => key !== ""));
}

/** The pinned text, in its own scroll, keeps the judged words and their bars in view (the regest view's marks). */
function showWords(card: HTMLElement, middle: number, keys: readonly string[]): void {
  const pinned = [...card.ownerDocument.querySelectorAll<HTMLElement>(".app-pinned-text")].find(
    (band) => band.getBoundingClientRect().top < middle,
  );
  const selector = keys
    .flatMap((key) => [
      `[data-evidence-keys~=${JSON.stringify(key)}]`,
      `[data-annotation-id^=${JSON.stringify(`evidence:${key}:`)}]`,
    ])
    .join(", ");
  const found =
    pinned === undefined || selector === ""
      ? []
      : [...pinned.querySelectorAll(selector)].map((mark) => mark.getBoundingClientRect());
  if (pinned === undefined || found.length === 0) return;
  const band = pinned.getBoundingClientRect();
  const [first, last] = [Math.min(...found.map((mark) => mark.top)), Math.max(...found.map((mark) => mark.bottom))];
  if (first < band.top || last > band.bottom)
    pinned.scrollBy({ top: first - band.top - Math.max(0, (band.height - (last - first)) / 2) });
}
