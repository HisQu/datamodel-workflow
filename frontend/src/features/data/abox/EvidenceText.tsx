import { useEffect, useRef } from "react";
import type { EvidenceRange } from "./aboxViewModel";

/** Split at every boundary so overlapping quotes retain both claims. */
export default function EvidenceText({ text, ranges, selected }: {
  text: string;
  ranges: readonly EvidenceRange[];
  selected: number | null;
}) {
  const container = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (selected !== null) container.current?.querySelector('[data-selected="true"]')?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [selected, text, ranges]);
  const points = Array.from(text);
  const boundaries = [...new Set([0, points.length, ...ranges.flatMap((range) => [range.start, range.end])])]
    .filter((offset) => offset >= 0 && offset <= points.length).sort((a, b) => a - b);
  return (
    <p ref={container} className="whitespace-pre-wrap leading-relaxed">
      {boundaries.slice(0, -1).map((start, index) => {
        const end = boundaries[index + 1] ?? points.length;
        const covering = ranges.filter((range) => range.start < end && range.end > start);
        const content = points.slice(start, end).join("");
        const active = covering.some((range) => range.statement === selected);
        return covering.length === 0 ? <span key={start}>{content}</span> : (
          <mark key={start} data-selected={active} className={active ? "bg-amber-300 text-black ring-2 ring-amber-700" : "bg-amber-100 text-black"}>{content}</mark>
        );
      })}
    </p>
  );
}
