import React, { useEffect, useId, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { CorpusRecord } from "../../api/corpusImports";
import AppButton from "../ui/AppButton";
import { FORM_CONTROL_CLASS } from "../ui/formStyles";
import { useCorpusRecords } from "./useCorpusRecords";

interface Props {
  label: string;
  disabled?: boolean;
  excludeIds?: string[];
  onSelect: (record: CorpusRecord) => boolean | void | Promise<boolean | void>;
}

/** Managed-source lookup; selected IDs are still resolved by the server on save. */
export default function SourcePicker({ label, disabled = false, excludeIds = [], onSelect }: Props) {
  const { t } = useTranslation();
  const inputId = useId();
  const listId = useId();
  const root = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const { records, nextAfter, loading, error, loadMore } = useCorpusRecords({
    query, limit: 20, enabled: open && !disabled,
  });
  const excluded = new Set(excludeIds);
  const visible = records.filter(record => !excluded.has(record.document_id));
  const errorText = error instanceof Error ? error.message : error ? t("corpus.loadFailed") : "";

  useEffect(() => setActive(-1), [query, open]);
  useEffect(() => {
    if (!open) return;
    const closeOutside = (event: PointerEvent) => {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", closeOutside);
    return () => document.removeEventListener("pointerdown", closeOutside);
  }, [open]);

  const choose = async (record: CorpusRecord) => {
    if (disabled) return;
    const selected = await onSelect(record);
    if (selected === false) return;
    setQuery(""); setOpen(false); setActive(-1);
  };

  return <div ref={root} className="relative space-y-2" onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
  }}>
    <label htmlFor={inputId}>{label}</label>
    <input id={inputId} className={FORM_CONTROL_CLASS} value={query} maxLength={120} disabled={disabled}
      role="combobox" aria-autocomplete="list" aria-expanded={open} aria-controls={open ? listId : undefined}
      aria-activedescendant={open && active >= 0 ? `${listId}-${active}` : undefined}
      onFocus={() => setOpen(true)} onChange={event => { setQuery(event.target.value); setOpen(true); }}
      onKeyDown={event => {
        if (event.key === "ArrowDown") {
          event.preventDefault(); setOpen(true);
          if (visible.length) setActive(value => Math.min(value + 1, visible.length - 1));
        } else if (event.key === "ArrowUp") {
          event.preventDefault();
          if (visible.length) setActive(value => Math.max(value - 1, 0));
        } else if (event.key === "Escape") {
          event.preventDefault(); setOpen(false); setActive(-1);
        } else if (event.key === "Enter" && open && active >= 0 && visible[active]) {
          event.preventDefault(); void choose(visible[active]);
        }
      }} />
    {open && <div className="app-card absolute z-20 max-h-72 w-full overflow-y-auto p-2 shadow-lg">
      <ul id={listId} role="listbox" aria-label={t("threads.searchRecords")}>
        {visible.map((record, index) => <li id={`${listId}-${index}`} key={record.document_id} title={record.current.revision}
          role="option" aria-selected={active === index} className="app-nav-item cursor-pointer px-2 py-2"
          onMouseDown={event => event.preventDefault()} onMouseEnter={() => setActive(index)}
          onClick={() => void choose(record)}>
          <strong className="block break-all">{record.document_id}</strong>
          <span className="app-help-text line-clamp-2 break-words">{record.preview}</span>
        </li>)}
      </ul>
      {loading && <p role="status">{t("common.loading")}</p>}
      {!loading && !visible.length && !error && <p className="app-help-text">{t("corpus.noMatchingRecords")}</p>}
      {errorText && <p className="app-error-text" role="alert">{errorText}</p>}
      {nextAfter && <AppButton size="sm" disabled={loading} onClick={loadMore}>{t("corpus.searchMore")}</AppButton>}
    </div>}
  </div>;
}
