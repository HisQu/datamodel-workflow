import React from "react";
import ModalShell from "../ui/ModalShell";
import VersionSelector, { VersionOption } from "../ui/VersionSelector";
import AppButton from "../ui/AppButton";
import MarkdownRenderer from "../ui/MarkdownRenderer";

interface OntologyVersionsDialogProps {
  isOpen: boolean;
  onClose: () => void;
  selectedTag: string;
  options: VersionOption[];
  onSelectTag: (nextTag: string) => void;
  loading: boolean;
  error: string | null;
  ttlProcessedContent?: string;
  changelogEntry?: string;
  t: (key: string, options?: Record<string, unknown>) => string;
}

export default function OntologyVersionsDialog({
  isOpen,
  onClose,
  selectedTag,
  options,
  onSelectTag,
  loading,
  error,
  ttlProcessedContent,
  changelogEntry,
  t,
}: OntologyVersionsDialogProps) {
  if (!isOpen) {
    return null;
  }

  return (
    <ModalShell
      title={t("ontologyField.ontologyVersions")}
      onClose={onClose}
      size="5xl"
      bodyClassName="flex-1 overflow-y-auto px-6 py-4"
      footer={
        <AppButton type="button" onClick={onClose} variant="secondary">
          {t("common.close")}
        </AppButton>
      }
    >
      <VersionSelector
        id="ontology-version-select"
        label={t("ontologyField.selectVersion")}
        value={selectedTag}
        options={options}
        onChange={onSelectTag}
        placeholder={t("ontologyField.chooseVersion")}
        disabled={loading || options.length === 0}
        loadingText={loading ? t("ontologyField.loadingVersions") : undefined}
        errorText={error ? t("ontologyField.errorLoading", { error }) : null}
      />

      <div className="mt-4">
        <div className="app-title mb-2 text-sm font-medium">{t("common.changelog")}</div>
        {changelogEntry ? (
          <MarkdownRenderer
            content={changelogEntry}
            collapsibleHeadings={false}
            className="prose prose-sm w-full max-w-none break-words"
          />
        ) : (
          <p className="app-help-text">{t("common.noChangelogEntry")}</p>
        )}
      </div>

      {ttlProcessedContent ? (
        <div className="mt-4">
          <div className="app-title mb-2 text-sm font-medium">{t("ontologyField.ttlProcessed")}</div>
          <div className="app-code-panel h-[300px] overflow-y-auto whitespace-pre-wrap p-3 font-mono text-xs">
            {ttlProcessedContent}
          </div>
        </div>
      ) : null}
    </ModalShell>
  );
}
