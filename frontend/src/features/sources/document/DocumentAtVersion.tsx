import { useCallback, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import ErrorNotice from "../../../errors/ErrorNotice";
import { chosenProjectPermits, useProjects } from "../../../projects/projectContext";
import { useLoad } from "../../../shared/loading/useLoad";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import ResizableSplitPane from "../../../ui/layout/ResizableSplitPane";
import OntologyBrowser from "../../ontology/OntologyBrowser";
import { readOntologySelectionFromQuery, withOntologySelection, ONTOLOGY_QUERY_KEYS } from "../../ontology/ontologySelection";
import { BESIDE_QUERY_KEY, BESIDE_THREAD_QUERY_KEY } from "../../threads/beside/besidePanes";
import ThreadView from "../../threads/page/ThreadView";
import StartThreadDialog from "../../threads/start/StartThreadDialog";
import DocumentHeader, { type DocumentBeside } from "./DocumentHeader";
import DocumentView from "./DocumentView";
import SegmentFocus from "./SegmentFocus";

interface DocumentAtVersionProps {
  reference: DocumentVersionRef;
  /** The segment the address names, shown on its own above the document. */
  segmentPath: string | null;
}

/**
 * One exact document version. With `?beside=ontology`, the ontology browser opens beside the
 * document; with `?beside=thread&thread=<id>`, a Thread (UX review §4.4; it replaces the fixed
 * "Split" view of v1). "Start Thread with…" starts one on this document (UX §4.6).
 */
export default function DocumentAtVersion({ reference, segmentPath }: DocumentAtVersionProps) {
  const { t } = useTranslation();
  const projects = useProjects();
  const [query, setQuery] = useSearchParams();
  const [starting, setStarting] = useState<{ segmentPath?: string } | null>(null);
  const besideThreadId = query.get(BESIDE_QUERY_KEY) === "thread" ? query.get(BESIDE_THREAD_QUERY_KEY) : null;
  const beside: DocumentBeside = query.get(BESIDE_QUERY_KEY) === "ontology" ? "ontology" : besideThreadId === null ? null : "thread";
  const { documentId, version } = reference;
  const load = useCallback(
    (signal: AbortSignal) => readSourceDocument({ documentId, version }, signal),
    [documentId, version],
  );
  const { state: document, reload } = useLoad(load);

  const closeBeside = () => {
    const next = new URLSearchParams(query);
    [BESIDE_QUERY_KEY, BESIDE_THREAD_QUERY_KEY, ...Object.values(ONTOLOGY_QUERY_KEYS)].forEach((key) => {
      next.delete(key);
    });
    return next;
  };
  const toggleOntologyBeside = () => {
    const next = closeBeside();
    if (beside !== "ontology") {
      next.set(BESIDE_QUERY_KEY, "ontology");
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
  const documentKey = document.status === "loaded" ? document.value.metadata["title"] ?? document.value.key : null;
  const documentPane = (
    <div className="space-y-4">
      <DocumentHeader
        reference={reference}
        documentKey={documentKey}
        beside={beside}
        onToggleOntologyBeside={toggleOntologyBeside}
        onCloseThreadBeside={() => { setQuery(closeBeside()); }}
        onStartThread={chosenProjectPermits(projects, "propose_change") ? () => { setStarting({}); } : null}
      />
      {segmentPath === null ? null : <SegmentFocus document={reference} segmentPath={segmentPath} onStartWorkflow={chosenProjectPermits(projects, "propose_change") ? () => { setStarting({ segmentPath }); } : undefined} />}
      {documentContent}
      {starting !== null ? (
        <StartThreadDialog subject={{ document: reference, label: documentKey ?? documentId, ...starting }} onClose={() => { setStarting(null); }} />
      ) : null}
    </div>
  );

  if (beside === null) {
    return documentPane;
  }
  return (
    <ResizableSplitPane
      storageKey={beside === "thread" ? "dmw.split.documentThread" : "dmw.split.documentOntology"}
      ariaLabel={t("sources.document.resizeBeside")}
      defaultLeftWidth={50}
      minLeftWidth={24}
      maxLeftWidth={76}
      minLeftPaneSize="320px"
      className="py-4"
      rightPaneClassName="border-t border-[var(--app-border)] pt-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-6rem)] lg:self-start lg:overflow-y-auto lg:border-t-0 lg:pl-4 lg:pt-0"
      left={documentPane}
      right={
        besideThreadId !== null && beside === "thread" ? (
          <ThreadView key={besideThreadId} threadId={besideThreadId} highlightedEntry={null} hostOfferId={null} beside={null} />
        ) : (
          <OntologyBrowser
            selection={readOntologySelectionFromQuery(query)}
            onSelectionChange={(selection) => {
              setQuery(withOntologySelection(query, selection));
            }}
            storageScope="beside"
          />
        )
      }
    />
  );
}
