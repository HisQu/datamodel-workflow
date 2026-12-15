import { scrollPaneOf } from "../../../shared/layout/scrollPane";

/** The regest view's sticky bands over its cards: the control row and the pinned text (theme/base/pinned-reading.css). */
const BANDS = ".app-regest-controls, .app-pinned-text";
const GAP = 8;

/**
 * Brings the card that holds `element` into the part of its pane the sticky bands leave free, by their height as it is
 * now: its head first, then as much of it as fits (the owner's image check, 15 Dec: a judged card under the band). A
 * choice opened (`open`) on a card taller than the free part puts the choice's start directly under the bands: its
 * heading names what it judges. The pinned text scrolls `marks` (statement keys; without, the card's own) into its view.
 */
export function showCard(element: HTMLElement, mode: "save" | "open" = "save", marks?: readonly string[]): void {
  const card = element.closest<HTMLElement>(".app-statement-card") ?? element;
  const pane = scrollPaneOf(card);
  const view = pane?.getBoundingClientRect() ?? { top: 0, bottom: window.innerHeight };
  // A band covers the pane's top while it is stuck there; one further down is in the flow, above its own cards.
  const middle = (view.top + view.bottom) / 2;
  const top = Math.max(view.top, ...[...card.ownerDocument.querySelectorAll(BANDS)].map((band) => band.getBoundingClientRect()).filter((band) => band.top < middle).map((band) => band.bottom));
  const { top: head, bottom: end } = card.getBoundingClientRect();
  const under = head - top - GAP;
  const fits = under < 0 ? under : Math.max(0, Math.min(end - view.bottom + GAP, under));
  const whole = end - head <= view.bottom - top - 2 * GAP;
  const by = mode === "save" || whole ? fits : element.getBoundingClientRect().top - top - GAP;
  if (by !== 0) (pane ?? window).scrollBy({ top: by });
  showWords(card, middle, marks ?? (card.dataset["statements"] ?? "").split(" ").filter((key) => key !== ""));
}

/** The pinned text, in its own scroll, keeps the judged words and their bars in view (the regest view's marks). */
function showWords(card: HTMLElement, middle: number, keys: readonly string[]): void {
  const pinned = [...card.ownerDocument.querySelectorAll<HTMLElement>(".app-pinned-text")].find((band) => band.getBoundingClientRect().top < middle);
  const selector = keys.flatMap((key) => [`[data-evidence-keys~=${JSON.stringify(key)}]`, `[data-annotation-id^=${JSON.stringify(`evidence:${key}:`)}]`]).join(", ");
  const found = pinned === undefined || selector === "" ? [] : [...pinned.querySelectorAll(selector)].map((mark) => mark.getBoundingClientRect());
  if (pinned === undefined || found.length === 0) return;
  const band = pinned.getBoundingClientRect();
  const [first, last] = [Math.min(...found.map((mark) => mark.top)), Math.max(...found.map((mark) => mark.bottom))];
  if (first < band.top || last > band.bottom) pinned.scrollBy({ top: first - band.top - Math.max(0, (band.height - (last - first)) / 2) });
}
