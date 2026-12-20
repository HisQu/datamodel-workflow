import { MagnifyingGlassIcon } from "@heroicons/react/24/outline";
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router";
import { classNames } from "../../../ui/styles/classNames";
import { helpLanguageOf } from "../content/helpLanguage";
import { searchHelp, type HelpSearchHit } from "../content/helpSearch";
import { helpPlaceHref } from "../helpArticles";

/**
 * Search within the help, in the top bar (WAI-ARIA combobox with a list): typing shows the
 * best sections, the arrows move, Enter opens one, Escape clears. "/" jumps here, as on most
 * documentation sites.
 */
export default function HelpSearch({ className }: { className?: string }) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const state: unknown = useLocation().state;
  const listId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const language = helpLanguageOf(i18n.resolvedLanguage);
  const hits = useMemo(() => searchHelp(language, query), [language, query]);
  const shown = open && query.trim() !== "";

  useEffect(() => {
    const onKeyDown = (event: globalThis.KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing =
        target !== null && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
      if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
        event.preventDefault();
        inputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
    };
  }, []);

  const choose = (hit: HelpSearchHit) => {
    setQuery("");
    setOpen(false);
    inputRef.current?.blur();
    void navigate(helpPlaceHref({ page: hit.page, section: hit.section }), { state });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setOpen(true);
      if (hits.length > 0)
        setActiveIndex((index) => (index + (event.key === "ArrowDown" ? 1 : hits.length - 1)) % hits.length);
    } else if (event.key === "Enter" && shown && hits[activeIndex] !== undefined) {
      event.preventDefault();
      choose(hits[activeIndex]);
    } else if (event.key === "Escape") {
      setQuery("");
      setOpen(false);
    }
  };

  return (
    <div className={classNames("relative", className)}>
      <MagnifyingGlassIcon
        className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 opacity-80"
        aria-hidden="true"
      />
      <input
        ref={inputRef}
        type="search"
        role="combobox"
        aria-label={t("help.search.label")}
        aria-expanded={shown}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={shown && hits[activeIndex] !== undefined ? `${listId}-${activeIndex}` : undefined}
        placeholder={t("help.search.placeholder")}
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setActiveIndex(0);
          setOpen(true);
        }}
        onFocus={() => {
          setOpen(true);
        }}
        onBlur={() => {
          setOpen(false);
        }}
        onKeyDown={onKeyDown}
        className="help-search-input w-full rounded-md py-1.5 pl-8 pr-3 text-sm"
      />
      {shown ? (
        <ul
          id={listId}
          role="listbox"
          aria-label={t("help.search.results")}
          className="app-surface absolute left-0 right-0 top-full mt-1 max-h-[70vh] overflow-y-auto rounded-lg border p-1 shadow-lg"
        >
          {hits.length === 0 ? (
            <li role="presentation" className="app-text-muted px-3 py-2 text-sm">
              {t("help.search.none", { query })}
            </li>
          ) : (
            hits.map((hit, index) => (
              <li
                key={`${hit.page}#${hit.section ?? ""}`}
                id={`${listId}-${index}`}
                role="option"
                aria-selected={index === activeIndex}
                // Chosen on mouse down, before the field's blur closes the list.
                onMouseDown={(event) => {
                  event.preventDefault();
                  choose(hit);
                }}
                onMouseEnter={() => {
                  setActiveIndex(index);
                }}
                className={classNames(
                  "cursor-pointer rounded-md px-3 py-2",
                  index === activeIndex && "app-nav-item-active",
                )}
              >
                <span className="app-text block text-sm font-semibold">
                  {hit.pageTitle}
                  {hit.heading === null ? null : <span className="font-normal"> › {hit.heading}</span>}
                </span>
                <span className="app-text-muted block text-xs">{hit.excerpt}</span>
              </li>
            ))
          )}
        </ul>
      ) : null}
    </div>
  );
}
