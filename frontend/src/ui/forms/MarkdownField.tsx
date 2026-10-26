import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import MarkdownRenderer from "../content/MarkdownRenderer";
import { classNames } from "../styles/classNames";
import { FORM_COMPACT_CONTROL_CLASS, FORM_LABEL_WITH_SPACING_CLASS } from "../styles/formStyles";

/**
 * A Markdown text with a preview of how participants and agents will read it. `labelHidden`
 * where a section title above already names it.
 */
export default function MarkdownField({ label, labelHidden = false, value, rows, onChange }: { label: string; labelHidden?: boolean; value: string; rows: number; onChange: (value: string) => void }) {
  const { t } = useTranslation();
  const id = useId();
  const [preview, setPreview] = useState(false);
  return (
    <div className="space-y-1">
      {labelHidden ? null : <p className={FORM_LABEL_WITH_SPACING_CLASS}>{label}</p>}
      <div className="flex gap-1" role="tablist" aria-label={label}>
        {[false, true].map((showsPreview) => (
          <button
            key={String(showsPreview)}
            type="button"
            role="tab"
            aria-selected={preview === showsPreview}
            aria-controls={id}
            className={classNames("app-page-switcher-button rounded px-2 py-0.5 text-xs", preview === showsPreview ? "app-nav-item-active" : "")}
            onClick={() => {
              setPreview(showsPreview);
            }}
          >
            {showsPreview ? t("authoring.markdown.preview") : t("authoring.markdown.write")}
          </button>
        ))}
      </div>
      {preview ? (
        <div id={id} className="app-surface-muted min-h-24 rounded p-3">
          {value.trim() === "" ? <p className="app-text-muted text-sm">{t("authoring.markdown.empty")}</p> : <MarkdownRenderer content={value} className="app-markdown text-sm" />}
        </div>
      ) : (
        <textarea id={id} aria-label={label} className={`${FORM_COMPACT_CONTROL_CLASS} font-mono text-xs`} rows={rows} value={value} onChange={(event) => { onChange(event.target.value); }} />
      )}
    </div>
  );
}
