import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { readSegment } from "../../../api/content/sourcesApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import type { CollectionVersionRef } from "../../../shared/references/contentReferences";
import AppButton from "../../../ui/buttons/AppButton";
import { FORM_CONTROL_CLASS, FORM_HELP_TEXT_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../../../ui/styles/formStyles";
import type { ThreadSubject } from "./StartThreadDialog";
import { addEntry, entryReference, moveEntry, selectionError } from "./entrySelection";
import { searchEntries } from "./searchEntries";

interface EntriesSectionProps {
  entries: readonly ThreadSubject[];
  corpusVersion: CollectionVersionRef;
  onChange: (entries: readonly ThreadSubject[]) => void;
  disabled?: boolean;
}

export default function EntriesSection({ entries, corpusVersion, onChange, disabled = false }: EntriesSectionProps) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [documentIndex, setDocumentIndex] = useState(0);
  const [path, setPath] = useState("");
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const { collectionId, commit } = corpusVersion;

  const load = useCallback((signal: AbortSignal) => searchEntries({ collectionId, commit }, search, signal, offset), [collectionId, commit, search, offset]);
  const { state: listing, reload } = useLoad(load);
  const results = listing.status === "loaded" ? listing.value.documents : [];
  const busy = listing.status === "loading";

  const add = async () => {
    const document = results[documentIndex];
    if (document === undefined) return;
    const segmentPath = path.trim();
    const candidate: ThreadSubject = { document: document.ref, label: document.key, ...(segmentPath === "" ? {} : { segmentPath }) };
    const error = selectionError(entries, candidate);
    if (error !== null) { setMessage(t(`threads.start.entries.${error}`)); return; }
    setAdding(true);
    setMessage(null);
    try {
      // Resolve the typed path against the exact document before adding it.
      if (segmentPath !== "") await readSegment(document.ref, segmentPath);
      onChange(addEntry(entries, candidate));
      setPath("");
    } catch { setMessage(t("threads.start.entries.segmentFailed")); }
    finally { setAdding(false); }
  };
  const locked = disabled || adding;

  return (
    <fieldset className="space-y-2" disabled={locked}>
      <legend className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.entries.label", { count: entries.length })}</legend>
      <ol className="space-y-2">
        {entries.map((entry, index) => (
          <li key={entryReference(entry)} className="flex flex-wrap items-center gap-2 text-sm">
            <span className="min-w-0 flex-1 break-words">{index + 1}. {entry.label}{entry.segmentPath === undefined ? "" : ` #${entry.segmentPath}`}</span>
            <AppButton size="sm" variant="secondary" disabled={locked || index === 0} onClick={() => { onChange(moveEntry(entries, index, -1)); }}>{t("threads.start.entries.up")}</AppButton>
            <AppButton size="sm" variant="secondary" disabled={locked || index === entries.length - 1} onClick={() => { onChange(moveEntry(entries, index, 1)); }}>{t("threads.start.entries.down")}</AppButton>
            <AppButton size="sm" variant="secondary" disabled={locked || entries.length === 1} onClick={() => { onChange(entries.filter((_, position) => position !== index)); }}>{t("threads.start.entries.remove")}</AppButton>
          </li>
        ))}
      </ol>
      <label className="block text-sm">
        <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.entries.search")}</span>
        <input className={FORM_CONTROL_CLASS} value={query} onChange={(event) => { setQuery(event.target.value); }} />
      </label>
      <AppButton size="sm" variant="secondary" disabled={locked} onClick={() => { setMessage(null); setDocumentIndex(0); setOffset(0); if (query === search) reload(); else setSearch(query); }}>{t("threads.start.entries.find")}</AppButton>
      {listing.status === "failed" ? <ErrorNotice error={listing.error} onRetry={reload} /> : null}
      {busy ? <p role="status" className={FORM_HELP_TEXT_CLASS}>{t("threads.start.entries.searching")}</p> : (
        <>
          <label className="block text-sm">
            <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.entries.document")}</span>
            <select className={FORM_CONTROL_CLASS} value={documentIndex} onChange={(event) => { setDocumentIndex(Number(event.target.value)); }}>
              {results.map((document, index) => <option key={entryReference({ document: document.ref, label: document.key })} value={index}>{document.key}</option>)}
            </select>
          </label>
          <div className="flex gap-2">
            <AppButton size="sm" disabled={offset === 0} onClick={() => { setDocumentIndex(0); setOffset(Math.max(0, offset - 30)); }}>{t("threads.start.entries.previous")}</AppButton>
            <AppButton size="sm" disabled={listing.status !== "loaded" || offset + results.length >= listing.value.totalDocumentCount} onClick={() => { setDocumentIndex(0); setOffset(offset + 30); }}>{t("threads.start.entries.next")}</AppButton>
          </div>
          {results.length === 0 ? <p className={FORM_HELP_TEXT_CLASS}>{t("threads.start.entries.empty")}</p> : null}
        </>
      )}
      <label className="block text-sm">
        <span className={FORM_LABEL_WITH_SPACING_CLASS}>{t("threads.start.entries.path")}</span>
        <input className={FORM_CONTROL_CLASS} value={path} placeholder="subentry.2/sentence.1" onChange={(event) => { setPath(event.target.value); }} />
      </label>
      <AppButton size="sm" variant="secondary" disabled={locked || busy || results.length === 0} onClick={() => { void add(); }}>{t("threads.start.entries.add")}</AppButton>
      <p className={FORM_HELP_TEXT_CLASS}>{t("threads.start.entries.hint")}</p>
      {message === null ? null : <p role="alert" className="text-sm">{message}</p>}
    </fieldset>
  );
}
