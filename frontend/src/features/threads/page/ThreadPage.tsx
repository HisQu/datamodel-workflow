import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useParams, useSearchParams } from "react-router";
import { entryNumberOfFragment } from "../../../shared/routing/appPaths";
import ErrorNotice from "../../../errors/ErrorNotice";
import ResizableSplitPane from "../../../ui/layout/ResizableSplitPane";
import OntologyBrowser from "../../ontology/OntologyBrowser";
import { readOntologySelectionFromQuery, withOntologySelection, ONTOLOGY_QUERY_KEYS } from "../../ontology/ontologySelection";
import { threadPageBeside, withThreadPageBeside, type ThreadPageBeside } from "../beside/besidePanes";
import SubjectDocumentPane from "../beside/SubjectDocumentPane";
import { useThreadOverview } from "../data/useThreadOverview";
import { useLiveThread } from "../live/threadLiveContext";
import ThreadView from "./ThreadView";

/**
 * `/threads/<id>[#<entry>]`, and `/threads/<id>/host-offers/<offer>` for a host offer's
 * recipient. `?beside=source` or `?beside=ontology` opens the Thread's subject document or
 * the ontology beside it (UX review §4.4).
 */
export default function ThreadPage() {
  const { threadId, offerId } = useParams();
  const location = useLocation();
  const [query, setQuery] = useSearchParams();

  if (threadId === undefined) {
    return <ErrorNotice error={{ kind: "invalidAddress", address: location.pathname }} className="p-4" />;
  }
  const open = threadPageBeside(query);
  const toggle = (pane: ThreadPageBeside) => {
    const next = withThreadPageBeside(query, open === pane ? null : pane);
    if (open === "ontology") {
      Object.values(ONTOLOGY_QUERY_KEYS).forEach((key) => {
        next.delete(key);
      });
    }
    setQuery(next);
  };
  const thread = (
    <ThreadView
      key={threadId}
      threadId={threadId}
      highlightedEntry={entryNumberOfFragment(location.hash)}
      hostOfferId={offerId ?? null}
      beside={{ open, toggle }}
    />
  );
  if (open === null) {
    return <div className="mx-auto max-w-4xl py-4">{thread}</div>;
  }
  return <ThreadWithBeside threadId={threadId} pane={open} thread={thread} query={query} setQuery={setQuery} />;
}

interface ThreadWithBesideProps {
  threadId: string;
  pane: ThreadPageBeside;
  thread: ReactNode;
  query: URLSearchParams;
  setQuery: (query: URLSearchParams) => void;
}

function ThreadWithBeside({ threadId, pane, thread, query, setQuery }: ThreadWithBesideProps) {
  const { t } = useTranslation();
  // The subject binding, read again when a logged settings change arrives live.
  const live = useLiveThread(threadId, null);
  const { state: overview } = useThreadOverview(threadId, live);
  let right: ReactNode = null;
  if (pane === "ontology") {
    right = (
      <OntologyBrowser
        selection={readOntologySelectionFromQuery(query)}
        onSelectionChange={(selection) => { setQuery(withOntologySelection(query, selection)); }}
        storageScope="beside"
      />
    );
  } else if (overview.status === "loaded") {
    right =
      overview.value.bindings.subject === null ? (
        <p className="app-text-muted text-sm">{t("threads.beside.noSubject")}</p>
      ) : (
        <SubjectDocumentPane subject={overview.value.bindings.subject} threadId={threadId} />
      );
  }
  return (
    <ResizableSplitPane
      storageKey={`dmw.split.thread.${pane}`}
      ariaLabel={t("threads.beside.resize")}
      defaultLeftWidth={55}
      minLeftWidth={30}
      maxLeftWidth={75}
      minLeftPaneSize="360px"
      className="py-4"
      rightPaneClassName="border-t border-[var(--app-border)] pt-4 lg:sticky lg:top-4 lg:max-h-[calc(100vh-6rem)] lg:self-start lg:overflow-y-auto lg:border-t-0 lg:pl-4 lg:pt-0"
      left={thread}
      right={right}
    />
  );
}
