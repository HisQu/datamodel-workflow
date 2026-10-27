import { useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import StartThreadDialog from "../../threads/start/StartThreadDialog";
import DocumentHeader from "./DocumentHeader";
import DocumentView from "./DocumentView";
import SegmentFocus from "./SegmentFocus";
import { documentDisplayName } from "./documentNames";
import { useSourceDocument } from "./useSourceDocument";

interface DocumentAtVersionProps {
  reference: DocumentVersionRef;
  /** The segment the address names, shown on its own above the document. */
  segmentPath: string | null;
}

/**
 * One exact document version. The data model or a Thread beside it is the split view's job
 * (F26, WA-10). The header's one start action works on the focused segment while there is
 * one, and on the whole document otherwise (F27).
 */
export default function DocumentAtVersion({ reference, segmentPath }: DocumentAtVersionProps) {
  const { t } = useTranslation();
  const projects = useProjects();
  const [starting, setStarting] = useState(false);
  const { documentId } = reference;
  const { state: document, reload } = useSourceDocument(reference);

  let documentContent: ReactNode;
  if (document.status === "loading") {
    documentContent = <LoadingIndicator label={t("sources.document.loading")} className="py-10" />;
  } else if (document.status === "failed") {
    documentContent = <ErrorNotice error={document.error} onRetry={reload} className="p-4" />;
  } else {
    documentContent = <DocumentView document={document.value} focusedSegmentPath={segmentPath} />;
  }
  const documentKey = document.status === "loaded" ? documentDisplayName(document.value) : null;
  return (
    <div className="space-y-4">
      <DocumentHeader
        reference={reference}
        documentKey={documentKey}
        segmentFocused={segmentPath !== null}
        onStartThread={chosenProjectPermits(projects, "propose_change") ? () => { setStarting(true); } : null}
      />
      {segmentPath === null ? null : <SegmentFocus document={reference} segmentPath={segmentPath} />}
      {documentContent}
      {starting ? (
        <StartThreadDialog
          subject={{ document: reference, label: documentKey ?? documentId, ...(segmentPath === null ? {} : { segmentPath }) }}
          onClose={() => { setStarting(false); }}
        />
      ) : null}
    </div>
  );
}
