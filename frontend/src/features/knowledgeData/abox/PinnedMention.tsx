import { useEffect, useLayoutEffect, useRef } from "react";
import type { ServedRegestView } from "../../../vendor/regest-view";

/**
 * The text part that holds an Erwähnung, its words lit, at the foot of the view's pinned control row (its `pinnedExtra`)
 * while the reader works on its entity's card: the entity section stands above every text, so no text's own pin reaches
 * it (the image check, 15 Dec: judging "too many or too few words" needs the words in their text). Inside the row it
 * stands directly under the controls whether they are stuck yet or not, and the row's height, which the view tracks,
 * counts it (theme/base/pinned-reading.css); a reader who unpinned the text has no row and gets none. It goes once that
 * card leaves the view.
 */
export default function PinnedMention({
  body,
  number,
  card,
  onGone,
}: {
  body: ServedRegestView;
  number: number;
  card: Element;
  onGone: () => void;
}) {
  const band = useRef<HTMLDivElement>(null),
    lit = useRef<HTMLElement>(null);
  useEffect(() => {
    const seen = new IntersectionObserver(([entry]) => {
      if (entry?.isIntersecting === false) onGone();
    });
    seen.observe(card);
    return () => {
      seen.disconnect();
    };
  }, [card, onGone]);
  const statement = body.results.flatMap((result) => result.statements).find((each) => each.number === number);
  const words = statement?.evidence.flatMap((span) =>
    span.start == null || span.end == null ? [] : [{ start: span.start, end: span.end }],
  )[0];
  // The innermost part that holds the words, by code points of the whole text, as the view places them.
  const part =
    words === undefined
      ? undefined
      : body.parts
          .flatMap((each) =>
            each.start != null && each.end != null && each.start <= words.start && words.end <= each.end
              ? [{ ...each, start: each.start, end: each.end }]
              : [],
          )
          .sort((a, b) => a.end - a.start - (b.end - b.start))[0];
  // The lit words stand in the middle of the band's own scroll.
  useLayoutEffect(() => {
    const [shown, mark] = [band.current?.getBoundingClientRect(), lit.current?.getBoundingClientRect()];
    if (shown !== undefined && mark !== undefined)
      band.current?.scrollBy({ top: mark.top - shown.top - (shown.height - mark.height) / 2 });
  }, [number]);
  if (words === undefined || part === undefined) return null;
  const chars = Array.from(part.text),
    from = words.start - part.start,
    to = words.end - part.start;
  return (
    <div ref={band} className="app-pinned-mention px-1 py-2" role="status">
      <p>
        {chars.slice(0, from).join("")}
        <mark ref={lit} className="app-evidence-focused">
          {chars.slice(from, to).join("")}
        </mark>
        {chars.slice(to).join("")}
      </p>
    </div>
  );
}
