import { useTranslation } from "react-i18next";
import { formatDocumentVersionRef, type DocumentVersionRef } from "../../../shared/references/contentReferences";
import AppButton from "../../../ui/buttons/AppButton";
import CopyReference from "../../../ui/content/CopyReference";
import ActionBar from "../../../ui/layout/ActionBar";
import { shortReference } from "../../../shared/references/shortReferences";
import Chip from "../../../ui/feedback/Chip";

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
    <header className="px-4 pt-4 sm:px-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <h2 className="app-text text-xl font-bold">
            {t("sources.document.title", { documentKey: documentKey ?? reference.documentId })}
          </h2>
          <Chip size="regular" title={reference.version}>
            {t("sources.document.version", { version: shortReference("gitObject", reference.version) })}
          </Chip>
          <CopyReference value={formatDocumentVersionRef(reference)} />
        </div>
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
    </header>
  );
}
