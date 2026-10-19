import { useCallback, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import ResizableSplitPane from "../../../ui/layout/ResizableSplitPane";
import OntologyBrowser from "../../ontology/OntologyBrowser";
import { readOntologySelectionFromQuery, withOntologySelection, ONTOLOGY_QUERY_KEYS } from "../../ontology/ontologySelection";
import DocumentHeader from "./DocumentHeader";
import DocumentView from "./DocumentView";
import SegmentFocus from "./SegmentFocus";

const BESIDE_QUERY_KEY = "beside";
const ONTOLOGY_BESIDE = "ontology";

interface DocumentAtVersionProps {
  reference: DocumentVersionRef;
  /** The segment the address names, shown on its own above the document. */
  segmentPath: string | null;
}

/**
 * One exact document version. With `?beside=ontology`, the ontology browser opens beside the
 * document (UX review §4.4; it replaces the fixed "Split" view of v1).
 */
export default function DocumentAtVersion({ reference, segmentPath }: DocumentAtVersionProps) {
  const { t } = useTranslation();
  const [query, setQuery] = useSearchParams();
  const ontologyBeside = query.get(BESIDE_QUERY_KEY) === ONTOLOGY_BESIDE;
  const { documentId, version } = reference;
  const load = useCallback(
    (signal: AbortSignal) => readSourceDocument({ documentId, version }, signal),
    [documentId, version],
  );
  const { state: document, reload } = useLoad(load);

  const toggleOntologyBeside = () => {
    const next = new URLSearchParams(query);
    if (ontologyBeside) {
      next.delete(BESIDE_QUERY_KEY);
      Object.values(ONTOLOGY_QUERY_KEYS).forEach((key) => {
        next.delete(key);
      });
    } else {
      next.set(BESIDE_QUERY_KEY, ONTOLOGY_BESIDE);
    }
    setQuery(next);
  };

  let documentContent: ReactNode;
  if (document.status === "loading") {
    documentContent = <LoadingIndicator label={t("sources.document.loading")} className="py-10" />;
  } else if (document.status === "failed") {
    documentContent = <ErrorNotice error={document.error} onRetry={reload} className="p-4" />;
  } else {
    documentContent = <DocumentView document={document.value} focusedSegmentPath={segmentPath} />;
  }
  const documentPane = (
    <div className="space-y-4">
      <DocumentHeader
        reference={reference}
        documentKey={document.status === "loaded" ? document.value.key : null}
        ontologyBeside={ontologyBeside}
        onToggleOntologyBeside={toggleOntologyBeside}
      />
      {segmentPath === null ? null : <SegmentFocus document={reference} segmentPath={segmentPath} />}
      {documentContent}
    </div>
  );

  if (!ontologyBeside) {
    return documentPane;
  }
  return (
    <ResizableSplitPane
      storageKey="dmw.split.documentOntology"
      ariaLabel={t("sources.document.resizeBeside")}
      defaultLeftWidth={50}
      minLeftWidth={24}
      maxLeftWidth={76}
      minLeftPaneSize="320px"
      className="py-4"
      rightPaneClassName="border-t border-[var(--app-border)] pt-4 lg:border-t-0 lg:pl-4 lg:pt-0"
      left={documentPane}
      right={
        <OntologyBrowser
          selection={readOntologySelectionFromQuery(query)}
          onSelectionChange={(selection) => {
            setQuery(withOntologySelection(query, selection));
          }}
          storageScope="beside"
        />
      }
    />
  );
}
