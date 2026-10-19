import { useTranslation } from "react-i18next";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import AppButton from "../../../ui/buttons/AppButton";
import ActionBar from "../../../ui/layout/ActionBar";
import { formatVersionForDisplay } from "./documentVersions";

export type DocumentBeside = "ontology" | "thread" | null;

interface DocumentHeaderProps {
  reference: DocumentVersionRef;
  /** The document's name from the import; `null` while the document is loading. */
  documentKey: string | null;
  beside: DocumentBeside;
  onToggleOntologyBeside: () => void;
  onCloseThreadBeside: () => void;
  /** `null` when the user may not start Threads in the chosen project. */
  onStartThread: (() => void) | null;
}

/** Title and actions of a document page; shown whether or not the document has loaded. */
export default function DocumentHeader({ reference, documentKey, beside, onToggleOntologyBeside, onCloseThreadBeside, onStartThread }: DocumentHeaderProps) {
  const { t } = useTranslation();

  return (
    <header className="space-y-1 px-4 pt-4 sm:px-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <h2 className="app-text text-xl font-bold">
          {t("sources.document.title", { documentKey: documentKey ?? reference.documentId })}
          <span className="app-chip ml-2 px-2 py-1 text-sm font-normal" title={reference.version}>
            {t("sources.document.version", { version: formatVersionForDisplay(reference.version) })}
          </span>
        </h2>
        <ActionBar>
          {onStartThread === null ? null : (
            <AppButton type="button" variant="primary" size="sm" onClick={onStartThread}>
              {t("sources.document.startThread")}
            </AppButton>
          )}
          {beside === "thread" ? (
            <AppButton type="button" variant="secondary" size="sm" onClick={onCloseThreadBeside} aria-pressed={true}>
              {t("sources.document.closeThreadBeside")}
            </AppButton>
          ) : null}
          <AppButton type="button" variant="secondary" size="sm" onClick={onToggleOntologyBeside} aria-pressed={beside === "ontology"}>
            {beside === "ontology" ? t("sources.document.closeOntologyBeside") : t("sources.document.openOntologyBeside")}
          </AppButton>
        </ActionBar>
      </div>
      <p className="app-text-muted break-all font-mono text-xs">{reference.documentId}</p>
    </header>
  );
}
