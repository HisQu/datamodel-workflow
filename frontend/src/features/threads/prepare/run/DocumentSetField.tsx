import { XMarkIcon } from "@heroicons/react/20/solid";
import { useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import type { SourceDocumentListPage } from "../../../../api/content/sourcesApi";
import ErrorNotice from "../../../../errors/ErrorNotice";
import { chipClassName } from "../../../../ui/styles/chipStyles";
import { useLoad } from "../../../../shared/loading/useLoad";
import type { CollectionVersionRef } from "../../../../shared/references/contentReferences";
import IconButton from "../../../../ui/buttons/IconButton";
import Field from "../../../../ui/forms/Field";
import SuggestionList from "../../../../ui/forms/SuggestionList";
import { nextSuggestionIndex, suggestionOptionId } from "../../../../ui/forms/suggestionNavigation";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS } from "../../../../ui/styles/formStyles";
import type { ThreadSubject } from "../threadIntent";
import { addEntry, entryReference, MAXIMUM_ENTRIES, selectionError } from "./entrySelection";
import { searchEntries } from "./searchEntries";

/** Wait this long after the last key before searching. */
const SEARCH_DELAY_MS = 250;
const NO_RESULTS: Promise<SourceDocumentListPage | null> = Promise.resolve(null);

interface DocumentSetFieldProps {
  entries: readonly ThreadSubject[];
  corpusVersion: CollectionVersionRef;
  onChange: (entries: readonly ThreadSubject[]) => void;
  disabled: boolean;
}

/**
 * The documents the work is about, as chips, and one search field that adds more (F31): it
 * replaces the start dialog's search, document list, paging, segment path and Add entry. The
 * first chip is the subject. The search is the corpus entry index by key and title until the
 * one search (P6, `features/search/`) is there; only `searchEntries` changes then.
 */
export default function DocumentSetField({ entries, corpusVersion, onChange, disabled }: DocumentSetFieldProps) {
  const { t } = useTranslation();
  const listId = useId();
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [activeIndex, setActiveIndex] = useState(0);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => { setSearch(query.trim()); setActiveIndex(0); }, SEARCH_DELAY_MS);
    return () => { window.clearTimeout(timer); };
  }, [query]);
  const { collectionId, commit } = corpusVersion;
  const load = useCallback(
    (signal: AbortSignal) => (search === "" ? NO_RESULTS : searchEntries({ collectionId, commit }, search, signal)),
    [collectionId, commit, search],
  );
  const { state: listing, reload } = useLoad(load);
  const results = listing.status === "loaded" && listing.value !== null ? listing.value.documents : [];

  const add = (document: (typeof results)[number]) => {
    const candidate: ThreadSubject = { document: document.ref, label: document.key };
    const error = selectionError(entries, candidate);
    setMessage(error === null ? null : t(`threads.prepare.documents.${error}`, { count: MAXIMUM_ENTRIES }));
    if (error === null) {
      onChange(addEntry(entries, candidate));
      setQuery("");
    }
  };

  return (
    <div className="space-y-2">
      {entries.length === 0 ? null : (
        <ul className="flex flex-wrap gap-1.5" aria-label={t("threads.prepare.documents.chosen", { count: entries.length })}>
          {entries.map((entry, index) => (
            <li key={entryReference(entry)} className={chipClassName("neutral", "small")}>
              <span>{entry.label}{entry.segmentPath === undefined ? "" : ` #${entry.segmentPath}`}</span>
              {index === 0 ? <span className="app-text-muted">· {t("threads.prepare.documents.subject")}</span> : null}
              <IconButton
                className="p-0.5"
                label={t("threads.prepare.documents.remove", { document: entry.label })}
                disabled={disabled}
                onClick={() => { onChange(entries.filter((_, position) => position !== index)); }}
              >
                <XMarkIcon className="h-3 w-3" aria-hidden="true" />
              </IconButton>
            </li>
          ))}
        </ul>
      )}
      <Field label={t("threads.prepare.documents.search")} hint={t("threads.prepare.documents.hint")}>
        {(control) => (
          <div className="relative">
            <input
              {...control}
              type="search"
              role="combobox"
              aria-expanded={results.length > 0}
              aria-controls={listId}
              aria-autocomplete="list"
              aria-activedescendant={results.length > 0 ? suggestionOptionId(listId, activeIndex) : undefined}
              className={FORM_CONTROL_CLASS}
              value={query}
              disabled={disabled}
              onChange={(event) => { setQuery(event.target.value); }}
              onKeyDown={(event) => {
                const next = nextSuggestionIndex(event.key, activeIndex, results.length);
                if (next !== null) {
                  event.preventDefault();
                  setActiveIndex(next);
                } else if (event.key === "Enter" && results[activeIndex] !== undefined) {
                  event.preventDefault();
                  add(results[activeIndex]);
                } else if (event.key === "Escape") {
                  setQuery("");
                }
              }}
            />
            {results.length > 0 && query.trim() !== "" ? (
              <SuggestionList
                id={listId}
                label={t("threads.prepare.documents.results")}
                items={results}
                activeIndex={activeIndex}
                itemKey={(document) => entryReference({ document: document.ref, label: document.key })}
                renderItem={(document) => document.key}
                onChoose={add}
                placement="below"
              />
            ) : null}
          </div>
        )}
      </Field>
      {listing.status === "failed" ? <ErrorNotice error={listing.error} onRetry={reload} compact={true} /> : null}
      {search !== "" && listing.status === "loaded" && results.length === 0 ? <p className={FORM_HELP_TEXT_CLASS}>{t("threads.prepare.documents.none")}</p> : null}
      {message === null ? null : <p role="alert" className="text-sm">{message}</p>}
    </div>
  );
}
