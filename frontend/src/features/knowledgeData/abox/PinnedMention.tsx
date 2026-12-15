import { useEffect, useRef } from "react";
import type { ServedRegestView } from "../../../vendor/regest-view";

/**
 * The text part that holds an Erwähnung, its words lit, pinned where a text's own pin stands (theme/base/pinned-reading.css)
 * while the reader works on its entity's card: the entity section stands above every text, so no text's own pin reaches
 * it (the image check, 15 Dec: judging "too many or too few words" needs the words in their text). It goes once that
 * card leaves the view.
 */
export default function PinnedMention({ body, number, card, onGone }: { body: ServedRegestView; number: number; card: Element; onGone: () => void }) {
  const band = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = band.current, row = element?.parentElement?.querySelector<HTMLElement>(".app-regest-controls");
    const sized = new ResizeObserver(() => { element?.style.setProperty("--regest-controls", `${String(row?.offsetHeight ?? 0)}px`); });
    if (row != null) sized.observe(row);
    const seen = new IntersectionObserver(([entry]) => { if (entry?.isIntersecting === false) onGone(); });
    seen.observe(card);
    return () => { sized.disconnect(); seen.disconnect(); };
  }, [card, onGone]);
  const statement = body.results.flatMap((result) => result.statements).find((each) => each.number === number);
  const words = statement?.evidence.flatMap((span) => (span.start == null || span.end == null ? [] : [{ start: span.start, end: span.end }]))[0];
  // The innermost part that holds the words, by code points of the whole text, as the view places them.
  const part = words === undefined ? undefined : body.parts
    .flatMap((each) => (each.start != null && each.end != null && each.start <= words.start && words.end <= each.end ? [{ ...each, start: each.start, end: each.end }] : []))
    .sort((a, b) => a.end - a.start - (b.end - b.start))[0];
  if (words === undefined || part === undefined) return null;
  const chars = Array.from(part.text), from = words.start - part.start, to = words.end - part.start;
  return (
    <div ref={band} className="app-pinned-text px-1 py-2" role="status">
      <p>{chars.slice(0, from).join("")}<mark className="app-evidence-focused">{chars.slice(from, to).join("")}</mark>{chars.slice(to).join("")}</p>
    </div>
  );
}
