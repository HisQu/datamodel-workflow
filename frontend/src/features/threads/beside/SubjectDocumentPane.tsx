import { useCallback } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import { readSourceDocument } from "../../../api/content/sourcesApi";
import { appPaths } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import { useLoad } from "../../../shared/loading/useLoad";
import { parseContentAddress, type DocumentVersionRef } from "../../../shared/references/contentReferences";
import LoadingIndicator from "../../../ui/feedback/LoadingIndicator";
import DocumentView from "../../sources/document/DocumentView";
import { BESIDE_QUERY_KEY, BESIDE_THREAD_QUERY_KEY } from "./besidePanes";

interface SubjectDocumentPaneProps {
  /** The Thread's subject binding: a document `VersionRef` or a `SegmentRef` (Q-49). */
  subject: string;
  threadId: string;
}

/** The exact document version a Thread works on, beside it. */
export default function SubjectDocumentPane({ subject, threadId }: SubjectDocumentPaneProps) {
  const { t } = useTranslation();
  const address = parseContentAddress(subject);
  if (address?.document.version == null) {
    return <ErrorNotice error={{ kind: "invalidAddress", address: subject }} />;
  }
  const reference: DocumentVersionRef = { documentId: address.document.documentId, version: address.document.version };
  const withThread = new URLSearchParams({ [BESIDE_QUERY_KEY]: "thread", [BESIDE_THREAD_QUERY_KEY]: threadId }).toString();
  const segment = address.segmentPath === null ? "" : `#${encodeURI(address.segmentPath)}`;
  const documentPage = `${appPaths.sourceDocument(reference)}?${withThread}${segment}`;
  return (
    <div className="space-y-2">
      <p className="text-xs">
        <Link to={documentPage} className="app-action-link">
          {t("threads.beside.openDocumentPage")}
        </Link>
      </p>
      <LoadedDocument reference={reference} segmentPath={address.segmentPath} />
    </div>
  );
}

function LoadedDocument({ reference, segmentPath }: { reference: DocumentVersionRef; segmentPath: string | null }) {
  const { t } = useTranslation();
  const { documentId, version } = reference;
  const load = useCallback((signal: AbortSignal) => readSourceDocument({ documentId, version }, signal), [documentId, version]);
  const { state, reload } = useLoad(load);
  if (state.status === "loading") {
    return <LoadingIndicator label={t("sources.document.loading")} className="py-10" />;
  }
  if (state.status === "failed") {
    return <ErrorNotice error={state.error} onRetry={reload} />;
  }
  return (
    <>
      <h3 className="app-title px-4 text-base font-semibold">{t("sources.document.title", { documentKey: state.value.key })}</h3>
      <DocumentView document={state.value} focusedSegmentPath={segmentPath} />
    </>
  );
}
