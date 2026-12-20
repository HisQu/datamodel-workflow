import type { SearchSnippet } from "../../../api/content/searchApi";
import { classNames } from "../../../ui/styles/classNames";

/** A search snippet with its matches highlighted at the spans the server names, rendered as text: its own brackets stay text (#218). */
export default function HighlightedSnippet({ snippet, className }: { snippet: SearchSnippet; className?: string }) {
  const parts = [];
  let position = 0;
  for (const [start, end] of snippet.matches) {
    if (start > position) parts.push(<span key={position}>{snippet.text.slice(position, start)}</span>);
    parts.push(
      <mark key={start} className="rounded-sm bg-amber-100 px-0.5 text-black">
        {snippet.text.slice(start, end)}
      </mark>,
    );
    position = end;
  }
  if (position < snippet.text.length) parts.push(<span key={position}>{snippet.text.slice(position)}</span>);
  return <span className={classNames("app-text-muted block text-xs", className)}>{parts}</span>;
}
