import { ChevronDownIcon, ChevronUpIcon } from "@heroicons/react/24/outline";
import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import IconButton from "../buttons/IconButton";
import { FORM_COMPACT_CONTROL_CLASS } from "../styles/formStyles";
import { rangesOf } from "./findMatches";

/** The page's two marks (`::highlight`, theme/base/marks.css), shared by all texts searched at once. */
const FOUND = "app-found";
const FOUND_CURRENT = "app-found-current";

/** Marks `ranges` without touching the rendered text; the returned function takes the marks away. */
function marked(name: string, ranges: readonly Range[]): () => void {
  // A browser without the highlight API still counts the matches and scrolls to them.
  if (!("highlights" in CSS)) return () => undefined;
  const highlight = CSS.highlights.get(name) ?? new Highlight();
  CSS.highlights.set(name, highlight);
  for (const range of ranges) highlight.add(range);
  return () => {
    for (const range of ranges) highlight.delete(range);
  };
}

/** Brings the match itself to the middle of each part that scrolls around it, the innermost first: its paragraph may be
 * longer than what shows. */
function scrollTo(range: Range): void {
  for (let part = range.startContainer.parentElement; part !== null; part = part.parentElement) {
    const { overflowX, overflowY } = getComputedStyle(part);
    if (![overflowX, overflowY].some((overflow) => overflow === "auto" || overflow === "scroll")) continue;
    const [match, shown] = [range.getBoundingClientRect(), part.getBoundingClientRect()];
    const aside = match.left < shown.left || match.right > shown.right;
    part.scrollBy({
      top: match.top + match.height / 2 - shown.top - shown.height / 2,
      left: aside ? match.left - shown.left - shown.width / 2 : 0,
    });
  }
}

/**
 * Finds words in a long rendered text, as an editor's find does: every match marked, the current one scrolled to, with
 * its number; Enter goes on, Shift+Enter back, Escape clears. For text read as rendered (a guide, a skill); source text
 * has the editor's own find (`SourceView`). `children` is one version of a text: mount it anew for another (`key`).
 */
export default function FindInText({ children }: { readonly children: ReactNode }) {
  const { t } = useTranslation();
  const text = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<readonly Range[]>([]);
  const [current, setCurrent] = useState(0);
  useEffect(() => marked(FOUND, found), [found]);
  useEffect(() => {
    const range = found[current];
    if (range === undefined) return undefined;
    scrollTo(range);
    return marked(FOUND_CURRENT, [range]);
  }, [found, current]);
  const find = (next: string) => {
    setQuery(next);
    setFound(text.current === null ? [] : rangesOf(text.current, next));
    setCurrent(0);
  };
  const go = (by: 1 | -1) => {
    if (found.length > 0) setCurrent((current + by + found.length) % found.length);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Enter") go(event.shiftKey ? -1 : 1);
    else if (event.key === "Escape") find("");
    else return;
    event.preventDefault();
  };
  return (
    <div className="space-y-2">
      <div role="search" className="app-surface sticky top-0 z-10 flex items-center gap-2 py-1">
        <input
          type="search"
          className={`${FORM_COMPACT_CONTROL_CLASS} min-w-0 max-w-sm`}
          aria-label={t("common.find.label")}
          placeholder={t("common.find.label")}
          value={query}
          onChange={(event) => {
            find(event.target.value);
          }}
          onKeyDown={onKeyDown}
        />
        <span role="status" className="app-text-muted shrink-0 text-xs">
          {query.trim() === ""
            ? null
            : found.length === 0
              ? t("common.find.none")
              : t("common.find.position", { current: current + 1, total: found.length })}
        </span>
        {found.length < 2 ? null : (
          <>
            <IconButton
              label={t("common.find.previous")}
              title={t("common.find.previous")}
              onClick={() => {
                go(-1);
              }}
            >
              <ChevronUpIcon className="h-4 w-4" aria-hidden="true" />
            </IconButton>
            <IconButton
              label={t("common.find.next")}
              title={t("common.find.next")}
              onClick={() => {
                go(1);
              }}
            >
              <ChevronDownIcon className="h-4 w-4" aria-hidden="true" />
            </IconButton>
          </>
        )}
      </div>
      <div ref={text}>{children}</div>
    </div>
  );
}
